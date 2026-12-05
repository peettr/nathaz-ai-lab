#!/usr/bin/env python3
"""Prepare fresh packages for #81002cca; no remote or solver actions."""
from pathlib import Path
import hashlib, json, re, shutil, subprocess

here = Path(__file__).resolve().parent
base = here.parent

def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def replace(s, old, new):
    assert s.count(old) == 1, old
    return s.replace(old, new, 1)

def patch(p, old, new):
    p.write_text(replace(p.read_text(), old, new))

def check(p):
    subprocess.run(['sha256sum', '-c', '--quiet', 'config.sha256'], cwd=p, check=True)

def clone(src, dst):
    check(src)
    shutil.copytree(src, dst)
    p = dst/'chain.json'
    d = json.loads(p.read_text())
    d['root'] = str(Path(d['root']).parent/dst.parent.name)
    p.write_text(json.dumps(d, indent=2)+'\n')
    return d

def finish(dst):
    for p in dst.glob('*.py'):
        compile(p.read_bytes(), str(p), 'exec')
    subprocess.run(['bash', '-n', str(dst/'job.sh')], check=True)
    (dst/'config.sha256').write_text(''.join(f'{sha(p)}  {p.relative_to(dst)}\n' for p in sorted(dst.rglob('*')) if p.is_file() and p.name!='config.sha256'))
    check(dst)

def card(root, hypothesis, change, cfg, limit, criteria):
    with (root/'EXPERIMENT_CARD.md').open('x') as f:
        f.write(f'# R50.1 A3 {root.name}\n\n① {hypothesis}\n\n② {change}\n\n③ {change} 配置 bundle/config.sha256 SHA-256 {sha(root/"bundle/config.sha256")}；种子 {cfg["seed"]}。\n\n④ {cfg["root"]}；1 节点 48 槽；{limit}；待提交。\n\n⑤ {criteria}\n')

def debug():
    dst=here/'bundle'
    cfg=clone(base/'debug_handoff_01/bundle',dst)
    d=dst/cfg['run']/'read1_01'
    start=str(json.loads((d/'segment.json').read_text())['start'])
    p=d/'system/controlDict'; old=p.read_text()
    new,n=re.subn(r'(?m)^(\s*timeStart\s+)283\.086921202(\s*;)',lambda m:m[1]+start+m[2],old)
    assert n==1
    p.write_text(new)
    assert re.sub(r'(?m)^(\s*timeStart\s+)'+re.escape(start)+r'(\s*;)',lambda m:m[1]+'283.086921202'+m[2],new)==old
    p=dst/'run_replica_segment.py'
    patch(p,"        if cfg['phase']=='read1':\n            print", """        if cfg['phase']=='read1':
            status={}
            for d in dest:
                require_averages(d/final)
                meta=d/final/'uniform/functionObjects/functionObjectProperties'
                if not meta.is_file():
                    raise RuntimeError(f'missing plain averaging metadata: {meta}')
                vals=[float(x) for x in re.findall(r'\\btotalTime\\s+([0-9.eE+-]+)\\s*;',meta.read_text())]
                if len(vals)<2 or not all(math.isclose(x,end-start,abs_tol=0.001) for x in vals):
                    raise RuntimeError(f'averaging duration mismatch {d.name}: {vals}')
                status[d.name]={'time':final,'totalTime':vals,'fields_and_state_present':True}
            evidence('fieldAverage_state.json',json.dumps(status,indent=2).encode()+b'\\n')
            print""")
    p=dst/'job.sh'
    patch(p,'R501_A3_handoff01','R501_A3_handoff02')
    patch(p,'/A3_rep/debug_handoff_01 ]]','/A3_rep/debug_handoff_02 ]]')
    finish(dst)
    card(here,'fieldAverage 在 read1 首步激活是否触发原生错误？','仅短测 read1 timeStart 提前至交接时刻；原有短测段末写盘保留；增加状态存在性与累计时长诊断。',cfg,'1h；不回写场；全根≤50e6 B','read1 正常退出、约50步，48分区统计场与状态存在且累计时长约0.03；若失败取原生首错。')

DIAG = '''
    evidence_root = Path(os.environ['A3_EVIDENCE_ROOT'])
    phase = a.segment.name
    def save_evidence(label, data):
        guard(len(data)+65536)
        occupied=int(sp.check_output(['du','-sb',str(evidence_root)]).split()[0])
        if occupied+len(data)+1_000_000 > int(os.environ['A3_FULL_ROOT_CAP']):
            raise RuntimeError('evidence write would exceed root cap')
        with (evidence_root/f'{phase}.{label}').open('xb') as f: f.write(data)
    def inventory(label):
        save_evidence(label,json.dumps({p.name:sorted(x.name for x in p.iterdir() if x.is_dir()) for p in dest},sort_keys=True).encode()+b'\\n')
    def solver_evidence(path, args, rc):
        from collections import deque
        save_evidence('launcher.json',json.dumps({'argv':args,'returncode':rc,'node':os.uname().nodename}).encode()+b'\\n')
        tail=deque(maxlen=200); first=[]; capture=False
        with path.open('rb') as f:
            for line in f:
                tail.append(line[-5000:])
                if not first and re.search(rb'FOAM FATAL|BAD TERMINATION|error while loading|MPI_Abort|HYDRA.*error|Fatal error in',line,re.I): capture=True
                if capture and len(first)<24: first.append(line[:4096])
        save_evidence('solver.log',b''.join(tail)[-1_000_000:])
        if first: save_evidence('first_error.txt',b''.join(first))
        inventory('after_solver_times.json')
'''

PUBLISH = '''
        # Immutable standalone time-field payload; mesh/addressing stay in the frozen precursor archive.
        handoff_tar=td/'discard5_checkpoint.tar'
        with tarfile.open(handoff_tar,'x') as tf:
            for r in ranks:
                restart=intermediate/r/time_name
                for f in ('U','p','nuTilda','nut','phi','uniform/time'):
                    if not any((restart/(f+s)).is_file() and (restart/(f+s)).stat().st_size for s in ('','.gz')):
                        raise RuntimeError(f'incomplete checkpoint {restart}/{f}')
                tf.add(restart,arcname=f'{r}/{time_name}')
        n=handoff_tar.stat().st_size
        cap=int(os.environ['A3_FULL_ROOT_CAP'])
        def shared_guard(remaining):
            occupied=int(sp.check_output(['du','-sb',str(root)]).split()[0])
            if occupied+remaining+6_000_000 > cap or shutil.disk_usage('/groups/kareem').free < 450_000_000_000+remaining+6_000_000:
                raise RuntimeError('handoff publication would breach disk or root guard')
            if time.monotonic() > float(os.environ['W2_DEADLINE_MONOTONIC']):
                raise RuntimeError('handoff publication wall reserve reached')
        shared_guard(n)
        h=hashlib.sha256(); left=n
        partial=root/'discard5_checkpoint.tar.partial'
        with handoff_tar.open('rb') as src, partial.open('xb') as target:
            while chunk:=src.read(4*1024*1024):
                shared_guard(left); target.write(chunk); h.update(chunk); left-=len(chunk)
            target.flush(); os.fsync(target.fileno())
        if left or partial.stat().st_size!=n or digest(partial)!=h.hexdigest():
            raise RuntimeError('handoff publication integrity failure')
        shared_guard(0)
        os.link(partial,root/'discard5_checkpoint.tar'); partial.unlink()
        with (root/'discard5_checkpoint.sha256').open('x') as f: f.write(f'{h.hexdigest()}  discard5_checkpoint.tar\\n')
        with (root/'discard5_checkpoint.json').open('x') as f:
            json.dump({'time':time_name,'ranks':len(ranks),'bytes':n,'node':os.uname().nodename,'mesh':p['mesh'],'mesh_sha256':p['mesh_sha']},f)
        remaining = cap-int(sp.check_output(['du','-sb',str(root)]).split()[0])-6_000_000
        if remaining<=0: raise RuntimeError('no remaining budget for read1')
'''

def prod(r):
    root=base/f'r{r}_v2'; dst=root/'bundle'; src=base/f'r{r}/bundle'
    cfg=clone(src,dst)
    p=dst/'replica_chain.py'
    patch(p,'import tempfile','import tempfile\nimport time')
    patch(p,'        # Never open statistical values;',PUBLISH+'        # Never open statistical values;')
    patch(p,"root/'read1.tar', int(sys.argv[1])", "root/'read1.tar', min(remaining,int(sys.argv[1]))")
    p=dst/'run_replica_segment.py'
    patch(p,"    deadline=float(os.environ['W2_DEADLINE_MONOTONIC'])", DIAG+"    deadline=float(os.environ['W2_DEADLINE_MONOTONIC'])")
    patch(p,'        progress=Path',"        inventory('restart_times.json')\n        progress=Path")
    patch(p,'            guard()\n            with (case/log)', "            guard()\n            if log=='solver.log': save_evidence('launch_started.json',json.dumps({'argv':args,'node':os.uname().nodename,'restart_time':name}).encode()+b'\\n')\n            first_step_saved=False\n            with (case/log)")
    patch(p,'                            if hits:\n                                with progress', "                            if hits:\n                                if log=='solver.log' and not first_step_saved:\n                                    save_evidence('first_progress.json',json.dumps({'observed_solver_time':hits[-1].decode('ascii'),'restart_time':name}).encode()+b'\\n')\n                                    first_step_saved=True\n                                with progress")
    patch(p,"                    if proc.returncode: raise RuntimeError(f'{args[0]} failed; scratch log {log}')\n",'')
    patch(p,'                        except sp.TimeoutExpired: os.killpg(proc.pid,signal.SIGKILL); proc.wait()', '''                        except sp.TimeoutExpired: os.killpg(proc.pid,signal.SIGKILL); proc.wait()
                    if log=='solver.log': solver_evidence(case/log,args,proc.returncode)
                if proc.returncode: raise RuntimeError(f'{args[0]} returned {proc.returncode}; see {phase}.{log}')''')
    p=dst/'job.sh'
    patch(p,f'-N R501_A3_r{r}',f'-N R501_A3_r{r}_v2')
    patch(p,f'/A3_rep/r{r} ]]',f'/A3_rep/r{r}_v2 ]]')
    patch(p,'#$ -j y\n#$ -o /dev/null','#$ -j n\n#$ -o .\n#$ -e .')
    patch(p,'set -eo pipefail','set -eo pipefail\nexport A3_FULL_ROOT_CAP=1350000000\nexport A3_EVIDENCE_ROOT="$PWD"')
    patch(p,'-le 999934464','-le $((A3_FULL_ROOT_CAP-65536))')
    patch(p,'998000000-USED','A3_FULL_ROOT_CAP-6000000-USED')
    finish(dst)
    immutable=[p for p in src.rglob('*') if p.is_file() and p.name not in {'config.sha256','job.sh','chain.json','replica_chain.py','run_replica_segment.py'}]
    with (root/'SHA256_ORIGINAL_VS_V2.tsv').open('x') as f:
        f.write('file\toriginal_sha256\tv2_sha256\n')
        for p in sorted(immutable):
            rel=p.relative_to(src); q=dst/rel
            assert p.read_bytes()==q.read_bytes(),rel
            f.write(f'{rel}\t{sha(p)}\t{sha(q)}\n')
    original=json.loads((src/'chain.json').read_text()); assert all(cfg[k]==v for k,v in original.items() if k!='root')
    print(root,len(immutable),sha(root/'SHA256_ORIGINAL_VS_V2.tsv'))
    card(root,'A3 在完全相同字典与种子下能否越过 read1 交接；失败时可否保留原生证据？','唯一改动＝包装器留证（含 discard5 检查点回写、作业根变更）；原生成器、字典、种子不变。',cfg,'96h；1.35e9 B 为申请值，未批不交','发布经校验的48分区 discard5 末场；read1 成功或保留原生失败证据。不读统计量。')

if __name__=='__main__':
    debug()
    for r in (1,2): prod(r)
