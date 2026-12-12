#!/usr/bin/env python3
"""One manually released segment, from extracted read-only mesh and checkpoint.
Node-local execution with deferred, bounded shared publication.
"""
import argparse, json, math, os, re, shutil, signal, subprocess as sp, tarfile, tempfile, time
from decimal import Decimal, InvalidOperation
from pathlib import Path
from rolling_v4 import complete_time_dirs, local_archive, normalize_post
from publish_v5 import Publisher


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

def restart_precision(name):
    if not re.fullmatch(r'[0-9]+(?:\.[0-9]+)?(?:[eE][+-]?[0-9]+)?', name) or not math.isfinite(float(name)):
        raise RuntimeError(f'invalid restart directory: {name!r}')
    return max(16, len(Decimal(name).as_tuple().digits))


def restart_control(text, name):
    precision = restart_precision(name)
    if len(re.findall(r'(?m)^timeFormat\s+general\s*;', text)) != 1:
        raise RuntimeError('expected exactly one general timeFormat')
    for key, value in {'startFrom':'startTime', 'startTime':name, 'timePrecision':str(precision)}.items():
        pattern = rf'(?m)^{key}[ \t]+[^;\n]+;'
        text, count = re.subn(pattern, f'{key} {value};', text)
        if key == 'startTime' and count == 0:
            text, count = re.subn(r'(?m)^startFrom startTime;', f'startFrom startTime;\nstartTime {name};', text)
        if count != 1:
            raise RuntimeError(f'expected unique top-level {key}, found {count}')
    return text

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
    p.add_argument('--release-read2',action='store_true')
    p.add_argument('--rolling-st-ref', type=Decimal)
    p.add_argument('--resume', action='store_true', help='checkpoint extracted into the checkpoint input directory')
    p.add_argument('--smoke-stop-after-publish', action='store_true')
    p.add_argument('--diagnostic-ranks', type=int, choices=(2,4))
    a=p.parse_args()
    cfg=json.loads((a.segment/'segment.json').read_text()); end=cfg['end']; start=cfg['start']; bundle=a.segment.resolve().parents[1]; ranks=48
    if cfg['reference_only'] or (cfg['phase']=='read2_conditional' and not a.release_read2): p.error('reference-only or unreleased conditional segment')
    if a.diagnostic_ranks is not None:
        if os.environ.get('W2_V4_DIAGNOSTIC') != '1' or a.diagnostic_ranks != int(os.environ.get('NSLOTS', '0')):
            p.error('diagnostic rank override requires matching scheduler allocation')
        ranks = a.diagnostic_ranks
    rolling = a.rolling_st_ref is not None
    if (a.resume or a.smoke_stop_after_publish) and not rolling:
        p.error('rolling mode is required')
    frozen_start = Decimal(str(start)); final_time = Decimal(str(end))
    if rolling:
        st = a.rolling_st_ref
        if not st.is_finite() or st <= 0 or cfg['stats_start'] is None or cfg['perturb'] or cfg['phase'] != 'read1':
            p.error('rolling checkpoints are only for non-perturbing read1 with positive St_ref')
        periods = (final_time-frozen_start)*st
        intervals = round(periods/5)
        if intervals < 2 or abs(periods-5*intervals) > Decimal('0.0001'):
            p.error('expected an integral number of five-period intervals')
        spacing = (final_time-frozen_start)/intervals
        ident = {'run':cfg['run'], 'segment':cfg['segment'], 'start':str(frozen_start),
                 'end':str(final_time), 'st_ref':str(st)}
        if a.resume:
            state = json.loads((a.checkpoint/'checkpoint.json').read_text())
            if any(state.get(k) != v for k,v in ident.items()) or state.get('ranks') != ranks:
                raise RuntimeError('checkpoint manifest does not match target read1')
            start = state['time']
            if not frozen_start < Decimal(start) < final_time:
                raise RuntimeError('checkpoint outside target read1 window')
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

    evidence_root = Path(os.environ['A3_EVIDENCE_ROOT'])
    phase = a.segment.name
    spool=Path(tempfile.mkdtemp(prefix='v5-spool-',dir=scratch))
    print(f'V5_LOCAL_SPOOL {spool}',flush=True)
    steady=int(os.environ['A3_FULL_ROOT_CAP'])
    peak=int(os.environ.get('W2_PEAK_ROOT_CAP',steady))
    injection=None
    if os.environ.get('W2_V5_DIAGNOSTIC')=='1' and a.smoke_stop_after_publish:
        if not evidence_root.resolve().is_relative_to(scratch):
            raise RuntimeError('injected disk readings require node-local publication')
        def injection():
            # Simulate a raised floor only when the first rolling write is ready.
            # Drop it after one recorded pause; the real 60 s retry still applies.
            if 'read1_latest_checkpoint.tar' in pub.pending and not pub.retry_at:
                return a.group_floor-1
            return a.group_floor+shutil.disk_usage(scratch).free
    elif evidence_root.resolve().is_relative_to(scratch):
        injection=lambda: a.group_floor+shutil.disk_usage(scratch).free
    pub=Publisher(evidence_root,a.shared_filesystem,a.group_floor,steady,peak,spool,probe=injection)
    def finish_state(reason):
        state=spool/f'{phase}.status.json'
        state.write_text(json.dumps({'phase':phase,'reason':reason[:1024],
                                     'pending':list(pub.pending)[:32],
                                     'local_spool':str(spool)})+'\n')
        print(state.read_text(),flush=True)
        pub.queue(state,state.name)
        pub.flush()
    def save_evidence(label, data):
        name=f'{phase}.{label}'
        local=spool/name
        with local.open('xb') as f: f.write(data)
        pub.queue(local,name)
        pub.flush()
    def inventory(label):
        save_evidence(label,json.dumps({p.name:sorted(x.name for x in p.iterdir() if x.is_dir()) for p in dest},sort_keys=True).encode()+b'\n')
    def solver_evidence(path, args, rc):
        from collections import deque
        save_evidence('launcher.json',json.dumps({'argv':args,'returncode':rc,'node':os.uname().nodename}).encode()+b'\n')
        tail=deque(maxlen=200); first=[]; capture=False
        with path.open('rb') as f:
            for line in f:
                tail.append(line[-5000:])
                if not first and re.search(rb'FOAM FATAL|BAD TERMINATION|error while loading|MPI_Abort|HYDRA.*error|Fatal error in',line,re.I): capture=True
                if capture and len(first)<24: first.append(line[:4096])
        save_evidence('solver.log',b''.join(tail)[-1_000_000:])
        if first: save_evidence('first_error.txt',b''.join(first))
        inventory('after_solver_times.json')
    deadline=float(os.environ['W2_DEADLINE_MONOTONIC'])
    stop_at=deadline-(0 if a.smoke_stop_after_publish or os.environ.get('W2_V5_DIAGNOSTIC')=='1' else 3600)
    def drain(until):
        while pub.pending:
            pub.flush()
            if not pub.pending or time.monotonic() >= until:
                break
            time.sleep(min(5,max(.05,until-time.monotonic())))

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
        control=case/'system/controlDict'
        control.write_text(restart_control(control.read_text(), name))
        for x,y in zip(src,dest):
            shutil.copytree(x/name,y/name)
            if not all(any((y/name/(f+s)).is_file() and (y/name/(f+s)).stat().st_size for s in ('','.gz')) for f in ('U','p','nuTilda','nut','phi','uniform/time')): raise RuntimeError(f'missing restart fields in {y}')
            if cfg['stats_start'] is not None and Decimal(str(start)) > Decimal(str(cfg['stats_start'])):
                require_averages(y/name)
        if a.resume and name != start:
            raise RuntimeError('literal checkpoint directory differs from manifest')
        if rolling:
            # Retain the native adjustableRunTime writer. Divide the remaining interval
            # into nominal five-period intervals including the original final write.
            intervals_left = round((final_time - Decimal(name))/spacing)
            if intervals_left < 1:
                raise RuntimeError('no complete interval remains')
            interval = (final_time - Decimal(name))/intervals_left
            text, count = re.subn(r'(?m)^writeInterval[ \t]+[^;\n]+;',
                                  f'writeInterval {interval:.17g};', control.read_text())
            if count != 1 or not re.search(r'(?m)^writeControl[ \t]+adjustableRunTime\s*;', text):
                raise RuntimeError('expected a single native adjustableRunTime cadence')
            control.write_text(text)
        prior = a.checkpoint/'postProcessing' if a.resume else None
        if a.resume and not prior.is_dir():
            raise RuntimeError('missing checkpoint diagnostic prefix')
        last_published = Decimal(name)
        def check_fields(d):
            fields = ('U','p','nuTilda','nut','phi','uniform/time')
            for key in fields:
                if not any((d/(key+suf)).is_file() and (d/(key+suf)).stat().st_size for suf in ('','.gz')):
                    raise RuntimeError(f'missing {key} in {d}')
            require_averages(d)
            if cfg['dr']:
                for field in ('delta','IDDESDeltaPaper.fd'):
                    if not any((d/(field+s)).is_file() and (d/(field+s)).stat().st_size for s in ('','.gz')):
                        raise RuntimeError(f'missing rolling delta output: {d}/{field}')
        def roll(completed):
            nonlocal last_published
            if not rolling:
                return
            if a.smoke_stop_after_publish and last_published>Decimal(name):
                if 'read1_latest_checkpoint.tar' not in pub.pending:
                    raise RuntimeError('intentional diagnostic termination after verified rolling checkpoint')
                return
            eligible = [x for x in complete_time_dirs(dest, last_published+interval/2, check_fields)
                        if Decimal(x) < final_time-Decimal('5e-8') and Decimal(x) < completed]
            if not eligible:
                return
            literal = eligible[0] if a.smoke_stop_after_publish else eligible[-1]
            with tempfile.TemporaryDirectory(dir=case, prefix='rolling-') as out:
                tmp = Path(out); pp = tmp/'postProcessing'; pp.mkdir()
                normalize_post(case/'postProcessing', pp, prior, Decimal(literal), Decimal(name) if a.resume else None)
                ar = local_archive(tmp/'snapshot.tar', case, dest, literal, ident, pp)
                local=spool/'read1_latest_checkpoint.tar'
                os.replace(ar,local)
                pub.queue(local,local.name,rolling=True)
                pub.event('checkpoint_local',literal=literal,bytes=local.stat().st_size)
            last_published = Decimal(literal)
            pub.flush()
            if a.smoke_stop_after_publish and local.name not in pub.pending:
                raise RuntimeError('intentional diagnostic termination after verified rolling checkpoint')
        def guard():
            if os.environ.get('W2_V5_DIAGNOSTIC') == '1' and shutil.disk_usage('/groups/kareem').free < 420_000_000_000:
                raise RuntimeError('diagnostic shared hard stop (420 GB)')
            if shutil.disk_usage(case).free < 2_000_000_000: raise RuntimeError('local scratch floor')
            if time.monotonic() >= stop_at: raise RuntimeError('segment wall reserve reached')
        inventory('restart_times.json')
        save_evidence('restart_control.json',json.dumps({'startFrom':'startTime','startTime':name,'timePrecision':restart_precision(name)}).encode()+b'\n')
        progress=Path(os.environ['W2_PROGRESS'])
        last_report=0
        def command(args,log):
            nonlocal last_report
            stop_reason='unexpected_wrapper_exit'
            guard()
            if log=='solver.log': save_evidence('launch_started.json',json.dumps({'argv':args,'node':os.uname().nodename,'restart_time':name}).encode()+b'\n')
            first_step_saved=False
            with (case/log).open('xb') as f:
                proc=sp.Popen(args,cwd=case,start_new_session=True,stdout=f,stderr=sp.STDOUT)
                try:
                    while proc.poll() is None:
                        guard()
                        pub.flush()
                        if a.smoke_stop_after_publish and last_published>Decimal(name):
                            shutil.copyfile(pub.journal,evidence_root/'publication.events.jsonl')
                            if 'read1_latest_checkpoint.tar' not in pub.pending:
                                raise RuntimeError('intentional diagnostic termination after verified rolling checkpoint')
                        now=time.monotonic()
                        if now-last_report >= (.05 if a.smoke_stop_after_publish else 5 if rolling else 300) or (log=='solver.log' and not first_step_saved):
                            with (case/log).open('rb') as reader:
                                reader.seek(-min(reader.seek(0,2),65536),2)
                                output=reader.read()
                            # Time alone may be printed just before a fatal step.
                            blocks=re.split(rb'(?m)^Time = ([0-9.eE+-]+)[ \t]*$',output)
                            hits=[h for h, body in zip(blocks[1::2],blocks[2::2])
                                  if Decimal(h.decode('ascii'))>Decimal(name)
                                  and re.search(rb'(?m)^ExecutionTime\s*=',body)]
                            if hits:
                                if log=='solver.log': roll(Decimal(hits[-1].decode('ascii')))
                                if log=='solver.log' and not first_step_saved:
                                    save_evidence('first_progress.json',json.dumps({'observed_solver_time':hits[-1].decode('ascii'),'restart_time':name}).encode()+b'\n')
                                    first_step_saved=True
                                with (spool/'progress.log').open('a') as pf: pf.write('Time = '+hits[-1].decode('ascii')+'\n')
                                last_report=now
                        time.sleep(.05 if a.smoke_stop_after_publish else 5)
                except Exception as exc:
                    stop_reason=str(exc)
                    raise
                finally:
                    if proc.poll() is None:
                        os.killpg(proc.pid,signal.SIGTERM)
                        try: proc.wait(15)
                        except sp.TimeoutExpired: os.killpg(proc.pid,signal.SIGKILL); proc.wait()
                    if log=='solver.log':
                        solver_evidence(case/log,args,proc.returncode)
                        with (case/log).open('rb') as lines:
                            steps=sum(bool(re.match(rb'^ExecutionTime\s*=',line)) for line in lines)
                        save_evidence('steps.json',json.dumps({'completed_steps':steps,'launcher_rc':proc.returncode}).encode()+b'\n')
                        if proc.returncode or stop_reason!='unexpected_wrapper_exit':
                            finish_state(stop_reason if stop_reason!='unexpected_wrapper_exit' else f'launcher returned {proc.returncode}')
                            drain(min(deadline-15,time.monotonic()+120))
                if proc.returncode: raise RuntimeError(f'{args[0]} returned {proc.returncode}; see {phase}.{log}')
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
        if a.resume:
            merged=case/'merged-postProcessing'; merged.mkdir()
            normalize_post(post, merged, prior, restart=Decimal(name))
            post=merged
        archive=case/'return.tar'
        with tarfile.open(archive,'x') as tf:
            for member in [post]+[d/final for d in dest]+([case/'perturb.log'] if cfg['perturb'] else []): tf.add(member,arcname='postProcessing' if member==post else str(member.relative_to(case)))
        n=archive.stat().st_size
        if n>a.return_cap: raise RuntimeError('authorized return cap exceeded')
        if a.output.is_relative_to(scratch):
            shutil.move(archive, a.output)
        else:
            if a.output.parent != evidence_root.resolve():
                raise RuntimeError('output outside publication root')
            local=spool/a.output.name
            os.replace(archive,local)
            pub.queue(local,a.output.name)
        drain(deadline-15)
        finish_state('solver_complete_publication_pending' if pub.pending else 'solver_complete')
        if pub.pending:
            raise RuntimeError(f'publication deferred through wall reserve; artifacts only on node: {spool}')
        print(json.dumps({'run':cfg['run'],'segment':cfg['segment'],'time':final,'bytes':n}))

if __name__=='__main__': main()
