import fcntl
import gzip
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import signal
import subprocess as sp
import sys
import tarfile
import tempfile
import time
from decimal import Decimal, InvalidOperation
from contextlib import contextmanager

FIELDS = ('U','p','nuTilda','nut','phi','uniform/time')
FUNCTIONS = ('forceCoeffs1','midCpCf','fourRingCp','sideCpV12a','correlationCp','inletP','shearU')
VARIANTS = ('W2-40','W2-20','W2-10','W2c')


def file_bytes(root):
    return sum(os.lstat(Path(d)/f).st_size for d, _, fs in os.walk(root) for f in fs)


def digest(p):
    h=hashlib.sha256()
    with p.open('rb') as f:
        for block in iter(lambda:f.read(8*1024*1024),b''): h.update(block)
    return h.hexdigest()


def field_exists(p):
    return any(f.is_file() and f.stat().st_size > 0 for f in (p,p.with_name(p.name+'.gz')))


def checkpoint(case, t, ranks=48):
    candidates=[]
    for p in (case/'processor0').iterdir():
        if not p.is_dir(): continue
        try: value=Decimal(p.name)
        except InvalidOperation: continue
        if value==t: candidates.append(p.name)
    if len(candidates)!=1: raise RuntimeError(f'ambiguous or missing exact checkpoint {t}: {candidates}')
    name=candidates[0]
    ps=[case/f'processor{i}' for i in range(ranks)]
    for p in ps:
        for f in FIELDS:
            if not field_exists(p/name/f): raise RuntimeError(f'missing checkpoint field {p/name/f}')
        m=p/name/'uniform/time'
        if m.is_file(): txt=m.read_text()
        else:
            with gzip.open(m.with_name('time.gz'),'rt') as fp: txt=fp.read()
        idx=re.search(r'(?m)^\s*index\s+(\d+)\s*;',txt)
        if not idx: raise RuntimeError(f'no time index at {m}')
        if p==ps[0]: ref=idx[1]
        if idx[1]!=ref: raise RuntimeError(f'different rank time index {m}')
    return name,ps


def checkpoint_members(case,t,ranks=48):
    name,ps=checkpoint(case,t,ranks)
    contents=[p/name for p in ps]
    if t==40:
        for p in ps:
            for f in ('points','faces','owner','neighbour','boundary','cellProcAddressing','faceProcAddressing','pointProcAddressing','boundaryProcAddressing'):
                if not field_exists(p/'constant/polyMesh'/f): raise RuntimeError(f'missing mesh member {p}/{f}')
            for f in FIELDS[:4]:
                if not field_exists(p/'0'/f): raise RuntimeError(f'missing initial field {p}/0/{f}')
        contents += [case/x for x in ('0','constant','system','ogrid_design.json')]
        contents += [p/d for p in ps for d in ('0','constant')]
    return contents


def trace_endpoints(case):
    targets={'forceCoeffs1': {'coefficient.dat'},'midCpCf': {'p','wallShearStress'},'fourRingCp': {'p'},'sideCpV12a': {'p'},'correlationCp': {'p'},'inletP': {'p'},'shearU': {'U'}}
    for name in FUNCTIONS:
        found=set()
        for f in (case/'postProcessing'/name).glob('*/*'):
            if not f.is_file() or f.name not in targets[name]: continue
            first=last=None
            for line in f.open():
                if not line.strip() or line.lstrip().startswith('#'): continue
                t=Decimal(line.split()[0]); assert t.is_finite()
                if last is not None and t <= last: raise RuntimeError(f'nonmonotone time for {f}')
                if first is None: first=t
                last=t
            if first is not None and first <= 40 and last >= Decimal('79.9'): found.add(f.name)
        if found!=targets[name]: raise RuntimeError(f'incomplete probe/force coverage for {name}: {found}')


class Driver:
    def __init__(self,root):
        self.root=root
        self.cfg=json.loads((root/'run.json').read_text())
        if self.cfg['root']!=str(root) or root.name not in VARIANTS or root.name!=self.cfg['variant']: raise RuntimeError('root mismatch')
        if not (root.parent/'batch.lock').is_file() or self.cfg['resources']=='PENDING' or self.cfg['cluster_release']=='PENDING': raise RuntimeError('not released')
        self.local=Path(os.environ['TMPDIR'])
        self._free(self.local,self.cfg['scratch_floor'])
        self.work=Path(tempfile.mkdtemp(prefix='R501_prec_',dir=self.local))
        self.case=self.work/'case'
        self.started=time.monotonic()
        self.deadline=self.started+3600*self.cfg['wall_hours']-600
        self.log=self.work/'solver.log'
        self.job=os.environ['JOB_ID']
        self.owned=False

    @staticmethod
    def _free(where,limit):
        if shutil.disk_usage(where).free < limit: raise RuntimeError(f'free space gate {where} < {limit}')

    @contextmanager
    def allowance(self,n,extra):
        with (self.root.parent/'batch.lock').open('r+b') as lk:
            fcntl.flock(lk,fcntl.LOCK_EX)
            self._free('/groups/kareem',self.cfg['group_floor']+n+extra)
            if file_bytes(self.root)+n+extra > self.cfg['cap']: raise RuntimeError('job write cap')
            if file_bytes(self.root.parent)+n+extra > self.cfg['batch_cap']: raise RuntimeError('batch write cap')
            yield

    def publish(self,source,name):
        n=source.stat().st_size
        if not n: raise RuntimeError(f'empty source {source}')
        dst=self.root/name
        with self.allowance(n,1048576):
            part=self.root/(name+'.partial')
            if dst.exists() or part.exists(): raise RuntimeError(f'output already exists: {dst}')
            with source.open('rb') as src, part.open('xb') as out:
                while True:
                    block=src.read(8*1024*1024)
                    if not block: break
                    self._free('/groups/kareem',self.cfg['group_floor']+len(block))
                    out.write(block)
                out.flush(); os.fsync(out.fileno())
            if digest(source)!=digest(part): raise RuntimeError(f'write digest mismatch {dst}')
            part.rename(dst)
        return digest(source)

    def append(self,name,text):
        payload=text.encode()
        with self.allowance(len(payload),65536):
            with (self.root/name).open('ab') as f: f.write(payload)

    def marker(self,name,text):
        payload=text.encode()
        with self.allowance(len(payload),65536):
            with (self.root/name).open('xb') as f: f.write(payload)

    def archive(self,name,paths,cwd):
        stage=self.work/name
        with tarfile.open(stage,'x') as tf:
            for p in paths: tf.add(p,arcname=str(p.relative_to(cwd)))
        out=self.publish(stage,name)
        stage.unlink()  # owned local temporary archive only
        self.append('archive.sha256',f'{out}  {name}\n')

    def guard(self):
        self._free('/groups/kareem',self.cfg['group_floor'])
        self._free(self.local,2000000000)
        if time.monotonic()>self.deadline: raise RuntimeError('wrapper time reserve reached')

    def command(self,args,logpath,tick=None):
        self.guard()
        with logpath.open('xb') as out, logpath.open('rb') as inp:
            proc=sp.Popen(args,cwd=self.case,stdout=out,stderr=sp.STDOUT,start_new_session=True)
            try:
                while proc.poll() is None:
                    self.guard()
                    if tick: tick(inp)
                    time.sleep(5)
                if proc.returncode: raise RuntimeError(f'{args[0]} rc={proc.returncode}')
                if tick: tick(inp)
            finally:
                if proc.poll() is None:
                    os.killpg(proc.pid,signal.SIGTERM)
                    try: proc.wait(15)
                    except sp.TimeoutExpired:
                        os.killpg(proc.pid,signal.SIGKILL); proc.wait()

    def solve(self):
        self.marker('attempt.started',f'{self.job}\n')
        self.owned=True
        self.append('progress.log',f'host={os.uname().nodename} TMPDIR={self.local} scratch_available={shutil.disk_usage(self.local).free} ranks=48\n')
        shutil.copytree(self.root/'case',self.case)
        for cmd in ('blockMesh','checkMesh','decomposePar'):
            path=self.work/(cmd+'.log')
            self.command([cmd],path)
            if cmd=='checkMesh':
                text=path.read_text()
                match=re.search(r'(?m)^\s*cells:\s*(\d+)\s*$',text)
                if not match or int(match[1])!=self.cfg['cells'] or 'Mesh OK.' not in text: raise RuntimeError('default checkMesh or cell count failed')
        state={'last':Decimal(0),'t40':False,'posted':0.,'end':False}
        def tick(inp):
            while True:
                offset=inp.tell(); record=inp.readline()
                if not record.endswith(b'\n'):
                    inp.seek(offset); break
                m=re.fullmatch(rb'Time = (\S+)\s*',record)
                if m: state['last']=Decimal(m[1].decode())
                if record.strip()==b'End': state['end']=True
            if state['last']<80 and time.monotonic()-state['posted']>=60:
                self.append('progress.log',f"Time = {state['last']}\n")
                state['posted']=time.monotonic()
            if state['last']>40 and not state['t40']:
                self.archive('checkpoint40.tar',checkpoint_members(self.case,40),self.case)
                state['t40']=True
        self.command(['mpiexec','-n','48','pimpleFoam','-parallel'],self.log,tick)
        if state['last']!=80 or not state['end'] or not state['t40']: raise RuntimeError(f'incomplete solver {state}')
        self.archive('checkpoint80.tar',checkpoint_members(self.case,80),self.case)
        self.append('progress.log','Time = 80\n')
        self.archive('diagnostics.tar',list(self.work.glob('*.log'))+[self.case/'postProcessing'],self.work)
        trace_endpoints(self.case)


def main():
    d=Driver(Path(sys.argv[1]))
    rc=1
    try:
        d.solve()
        rc=0
    except Exception as err:
        print(str(err),file=sys.stderr)
        if d.owned:
            try: d.append('progress.log',f'ERROR {err}\n')
            except Exception: pass
            try:
                logs=list(d.work.glob('*.log'))
                pp=d.case/'postProcessing'
                if pp.is_dir(): logs.append(pp)
                if logs and not (d.root/'diagnostics.tar').exists(): d.archive('partial-diagnostics.tar',logs,d.work)
            except Exception: pass
    finally:
        if d.owned:
            try: d.marker('run.exitcode',f'{rc}\n')
            except Exception as err:
                print(f'No shared exit marker: {err}',file=sys.stderr); rc=1
    return rc

if __name__=='__main__': sys.exit(main())
