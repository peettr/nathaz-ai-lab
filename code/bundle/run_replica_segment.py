#!/usr/bin/env python3
"""One manually released segment, from extracted read-only mesh and checkpoint.
No scheduler or remote commands. Checks caps before the sole shared copy.
"""
import argparse, json, math, os, re, shutil, signal, subprocess as sp, tarfile, tempfile, time
from decimal import Decimal, InvalidOperation
from pathlib import Path


def instant(root, expected):
    names=[]
    for p in root.iterdir():
        if not p.is_dir(): continue
        try: t=Decimal(p.name)
        except InvalidOperation: continue
        if t.is_finite() and abs(t-Decimal(str(expected))) < Decimal('5e-8'): names.append(p.name)
    if len(names)!=1: raise RuntimeError(f'{root}: expected single time near {expected}; got {names}')
    return names[0]


AVERAGES = ("UMean", "UPrime2Mean", "pMean", "pPrime2Mean",
            "uniform/functionObjects/functionObjectProperties")

def require_averages(time_dir):
    missing = [f for f in AVERAGES if not any(
        (time_dir/(f+s)).is_file() and (time_dir/(f+s)).stat().st_size
        for s in ("", ".gz"))]
    if missing:
        raise RuntimeError(f"missing statistics restart data in {time_dir}: {missing}")

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('segment','mesh','checkpoint','output'): p.add_argument(k,type=Path)
    p.add_argument('--shared-filesystem',type=Path,required=True); p.add_argument('--group-floor',type=int,required=True); p.add_argument('--return-cap',type=int,required=True)
    p.add_argument('--release-read2',action='store_true'); a=p.parse_args()
    cfg=json.loads((a.segment/'segment.json').read_text()); end=cfg['end']; start=cfg['start']; bundle=a.segment.resolve().parents[1]; ranks=48
    if cfg['reference_only'] or (cfg['phase']=='read2_conditional' and not a.release_read2): p.error('reference-only or unreleased conditional segment')
    a.output=a.output.resolve()
    if a.output.exists(): raise FileExistsError(a.output)
    scratch=Path(os.environ['TMPDIR']).resolve()
    mount=sp.check_output(['findmnt','-n','-T',str(scratch),'-o','FSTYPE'],text=True).strip()
    if mount not in {'ext4','xfs','btrfs','zfs','tmpfs'}: raise RuntimeError(f'not a supported local filesystem: {mount}')
    if not os.access(scratch,os.W_OK) or shutil.disk_usage(scratch).free<30_000_000_000: raise RuntimeError('node scratch inaccessible or too small')
    if cfg['dr']:
        so=Path(os.environ['DESCOVER_PAPER_LIB']).resolve(strict=True)
        import hashlib
        if so.name!='libDEScoverPaper_f17f4d1.so' or not hashlib.sha256(so.read_bytes()).hexdigest().startswith('a5fa335a'): raise RuntimeError('unexpected DEScover library')
        os.environ['LD_LIBRARY_PATH']=str(so.parent)+':'+os.environ.get('LD_LIBRARY_PATH','')
    deadline=float(os.environ['W2_DEADLINE_MONOTONIC'])
    with tempfile.TemporaryDirectory(prefix='w2-segment-',dir=scratch) as td:
        case=Path(td); shutil.copytree(bundle/cfg['arm']/'case',case,dirs_exist_ok=True); shutil.copyfile(a.segment/'system/controlDict',case/'system/controlDict')
        src=[]; dest=[]
        for rank in range(ranks):
            name=f'processor{rank}'; dest.append(case/name); src.append(a.checkpoint/name)
            shutil.copytree(a.mesh/name/'constant',dest[-1]/'constant')
            shutil.copytree(a.mesh/name/'0',dest[-1]/'0')
        names={instant(d,start) for d in src}
        if len(names)!=1: raise RuntimeError('rank restart time-name mismatch')
        name=names.pop()
        for x,y in zip(src,dest):
            shutil.copytree(x/name,y/name)
            if not all(any((y/name/(f+s)).is_file() for s in ('','.gz')) for f in ('U','p','nuTilda','nut','phi','uniform/time')): raise RuntimeError(f'missing restart fields in {y}')
            if cfg['stats_start'] is not None and start > cfg['stats_start']:
                require_averages(y/name)
        # Global write interval and desired checkpoint phase are relative to this actual start.
        def guard(extra=0):
            if shutil.disk_usage(a.shared_filesystem).free < a.group_floor+extra: raise RuntimeError('shared floor')
            if shutil.disk_usage(case).free<2_000_000_000: raise RuntimeError('local scratch floor')
            if time.monotonic()>deadline: raise RuntimeError('segment wall reserve reached')
        progress=Path(os.environ['W2_PROGRESS'])
        last_report=0
        def command(args,log):
            nonlocal last_report
            guard()
            with (case/log).open('xb') as f:
                proc=sp.Popen(args,cwd=case,start_new_session=True,stdout=f,stderr=sp.STDOUT)
                try:
                    while proc.poll() is None:
                        guard()
                        now=time.monotonic()
                        if now-last_report >= 300:
                            last_report=now
                            with (case/log).open('rb') as reader:
                                reader.seek(-min(reader.seek(0,2),65536),2)
                                hits=re.findall(rb'(?m)^Time = ([0-9.eE+-]+)\s*$',reader.read())
                            if hits:
                                with progress.open('a') as pf: pf.write('Time = '+hits[-1].decode('ascii')+'\n')
                        time.sleep(5)
                    if proc.returncode: raise RuntimeError(f'{args[0]} failed; scratch log {log}')
                finally:
                    if proc.poll() is None:
                        os.killpg(proc.pid,signal.SIGTERM)
                        try: proc.wait(15)
                        except sp.TimeoutExpired: os.killpg(proc.pid,signal.SIGKILL); proc.wait()
        if cfg['perturb']:
            command(['mpiexec','-n',str(ranks),'postProcess','-parallel','-func','writeCellCentres','-time',name],'centres.log')
            command([os.sys.executable,str(bundle/'perturb.py'),str(case),name,cfg['arm'],cfg['run'].split('_r')[1]],'perturb.log')
        command(['mpiexec','-n',str(ranks),'pimpleFoam','-parallel'],'solver.log')
        names={instant(d,end) for d in dest}
        if len(names)!=1: raise RuntimeError('rank final time-name mismatch')
        final=names.pop()
        for d in dest:
            if not all(any((d/final/(x+s)).is_file() and (d/final/(x+s)).stat().st_size for s in ('','.gz')) for x in ('U','p','nuTilda','nut','phi','uniform/time')): raise RuntimeError(f'incomplete final checkpoint {d/final}')
        if cfg['stats_start'] is not None and end > cfg['stats_start']:
            for d in dest:
                require_averages(d/final)
        if cfg['dr'] and any(not all((d/final/f).is_file() for f in ('delta','IDDESDeltaPaper.fd')) for d in dest): raise RuntimeError('missing delta output')
        with (case/'solver.log').open('rb') as f:
            f.seek(-min(f.seek(0,2),4096),2); tail=f.read()
            if not re.search(rb'(?m)^End\s*$',tail): raise RuntimeError('no solver End')
        post=case/'postProcessing'
        if not all(any((post/x).glob('*/*')) for x in ('forceCoeffs1','shearU','sideCpV12a','midCpCf','fourRingCp','correlationCp','inletP')): raise RuntimeError('missing probes/forces')
        archive=case/'return.tar'
        with tarfile.open(archive,'x') as tf:
            for member in [post]+[d/final for d in dest]+([case/'perturb.log'] if cfg['perturb'] else []): tf.add(member,arcname=str(member.relative_to(case)))
        n=archive.stat().st_size
        if n>a.return_cap: raise RuntimeError('authorized return cap exceeded')
        if a.output.is_relative_to(scratch):
            shutil.move(archive, a.output)
            print(json.dumps({'run':cfg['run'],'segment':cfg['segment'],'time':final,'bytes':n}))
            return
        guard(n+65536)
        # A distinct .partial file is not a publishable checkpoint. Link only on final byte confirmation.
        partial=a.output.with_name(a.output.name+'.partial')
        with archive.open('rb') as src,partial.open('xb') as dst:
            done=0
            while chunk:=src.read(4*1024*1024):
                guard(n-done+65536); dst.write(chunk); done+=len(chunk)
            dst.flush(); os.fsync(dst.fileno())
        if done!=n or partial.stat().st_size!=n: raise RuntimeError('incomplete transfer')
        if a.output.exists(): raise FileExistsError(a.output)
        partial.rename(a.output)
        print(json.dumps({'run':cfg['run'],'segment':cfg['segment'],'time':final,'bytes':n}))

if __name__=='__main__': main()
