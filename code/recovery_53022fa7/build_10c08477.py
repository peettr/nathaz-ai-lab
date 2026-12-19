from pathlib import Path
import csv, hashlib, json, shutil, subprocess
from decimal import Decimal

base=Path(__file__).resolve().parent
prod=base.parent
out=base/'submit_10c08477'
remote=Path('/groups/kareem/[用户]/R50_1_w2_prod_20261203')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
worker='''import hashlib,json,os,shutil,subprocess as sp,sys,time,tarfile
from pathlib import Path
from decimal import Decimal
from publish_v5 import Publisher
root=Path.cwd(); m=json.loads(Path('plan_recovery.json').read_text()); assert str(root)==m['root']
scratch=Path(os.environ['TMPDIR']).resolve(strict=True)
assert sp.check_output(['findmnt','-n','-T',str(scratch),'-o','SOURCE'],text=True).strip().startswith('/dev/')
assert os.access(scratch,os.W_OK) and shutil.disk_usage(scratch).free>=30_000_000_000
spool=Path(os.environ['V5_JOB_SPOOL']); steady=m['steady']; peak=m['peak']; deadline=float(os.environ['W2_DEADLINE_MONOTONIC'])
pub=Publisher(root,'/groups/kareem',450_000_000_000,steady,peak,spool)
ranks=[f'processor{i}' for i in range(48)]
mesh=spool/'mesh'; init=spool/'initial'; hand=spool/'handoff'
for d in (mesh,init,hand):d.mkdir()
def unpack(archive,expected,dest,members):
    if expected:
        h=hashlib.sha256()
        with open(archive,'rb') as f:
            for b in iter(lambda:f.read(4<<20),b''):h.update(b)
        if h.hexdigest()!=expected:raise RuntimeError('input digest mismatch: '+str(archive))
    sp.run(['tar','--no-same-owner','--no-same-permissions','-xf',str(archive),'-C',str(dest),'--',*members],check=True)
def publish(name,text):
    p=spool/name
    with p.open('x') as f:f.write(text)
    pub.queue(p,name); pub.flush()
def run(segment,source,dest,cap,rolling=False):
    args=[sys.executable,'-u',str(root/'run_replica_segment.py'),str(root/segment),str(mesh),str(source),str(dest),'--shared-filesystem','/groups/kareem','--group-floor','450000000000','--return-cap',str(cap)]
    if rolling:args+=['--rolling-st-ref',m['st_ref']]
    log=spool/(Path(segment).name+'.wrapper.local')
    with log.open('x') as f:rc=sp.run(args,stdout=f,stderr=sp.STDOUT).returncode
    with log.open('rb') as f:
        f.seek(-min(f.seek(0,2),32768),2); tail=f.read().decode(errors='replace')
    publish(Path(segment).name+'.wrapper.log',tail)
    if rc:raise RuntimeError(f'segment {segment} failed: {rc}')
    return json.loads(tail.strip().splitlines()[-1])
rc=1; reason='not complete'
try:
    publish('run.started',os.environ['JOB_ID']+'\\n')
    unpack(m['mesh'],m['mesh_sha'],mesh,[f'{r}/{k}' for r in ranks for k in ('constant','0')]); unpack(m['archive'],m['archive_sha'],init,[f"{r}/{m['literal']}" for r in ranks])
    if m['phase']=='discard20':
        run(m['run']+'/discard20_01',init,root/'discard20.tar',steady-8_000_000); final=root/'discard20.tar'
    else:
        if m['phase']=='chain':
            ar=spool/'discard5.tar'; info=run(m['run']+'/discard5_01',init,ar,2_000_000_000); t=info['time']; unpack(ar,None,hand,[f'{r}/{t}' for r in ranks]);
            with tarfile.open(ar) as tf:
                audit=json.load(tf.extractfile('perturb.log'))
            if audit['seed']!=m['seed'] or not 0<audit['modified_cells']<=audit['total_cells']: raise RuntimeError('perturbation audit mismatch')
            publish('perturbation.json',json.dumps(audit)+'\\n')
        else: hand=init
        final=root/'read1.tar'; run(m['run']+'/read1_01',hand,final,steady-8_000_000,True)
    h=hashlib.sha256()
    with final.open('rb') as f:
        for b in iter(lambda:f.read(4<<20),b''):h.update(b)
    publish('archive.sha256',h.hexdigest()+'  '+final.name+'\\n'); rc=0; reason='complete'
except Exception as e: reason=str(e)[:2000]; print(reason,flush=True)
finally:
    publish('recovery.status.json',json.dumps({'reason':reason,'rc':rc,'node':os.uname().nodename})+'\\n')
    publish('run.exitcode',str(rc)+'\\n')
    while pub.pending and time.monotonic()<deadline-30:
        pub.flush()
        if pub.pending:time.sleep(min(60,max(1,deadline-30-time.monotonic())))
sys.exit(rc)
'''
wall=[60,72,120,114,150,162,144,126]
rows=list(csv.DictReader((base/'RECOVERY_ROOTS.tsv').open(),delimiter='\t'))
for i,row in enumerate(rows):
 target=row['target']; old=json.loads((base/target/'PREP_MANIFEST.json').read_text()); src=prod/old['local_source']; root=out/target
 if (root/'EXPERIMENT_CARD.md').exists(): continue
 root.mkdir(parents=True,exist_ok=True)
 for name,digest in old['frozen_input_sha256'].items():
  assert sha(src/name)==digest,(target,name); dest=root/name;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(src/name,dest)
 for name in ('rolling_v4.py','run_replica_segment.py'):shutil.copyfile(base/name,root/name)
 pub=prod/'A4/debug_checkpoint_v5_53022fa7_py39/publish_v5.py';assert sha(pub)=='49e96e86c9e8d60639612d056c82e4f8c58db23b21d78d1f4a7213b527d274d8';shutil.copyfile(pub,root/pub.name)
 orig=old['original_config']; arm=target.split('/')[0]
 if arm=='B0':
  orig=json.loads((src/'plan.json').read_text())
  m=dict(phase='discard20',run=arm,mesh=orig['precursor']+'/checkpoint40.tar',mesh_sha=orig['archives']['checkpoint40.tar'],archive=orig['precursor']+'/checkpoint80.tar',archive_sha=orig['archives']['checkpoint80.tar'],literal='80',st_ref=str(orig['st_ref']),steady=1400000000,peak=1400000000)
 else:
  s=old.get('restart',dict(archive=orig['discard20'],sha256=orig['discard20_sha'],time=orig['discard20_time']))
  st={'A4':'0.1231','A2':'0.1293','A0':'0.13459903841979137'}[arm]
  cfg=json.loads((root/orig['run']/'read1_01/segment.json').read_text(),parse_float=Decimal)
  periods=(cfg['end']-cfg['start'])*Decimal(st);assert abs(periods-(20 if arm=='A0' else 30))<Decimal('0.0001'),periods
  m=dict(phase='read1' if i==0 else 'chain',run=orig['run'],seed=orig['seed'],mesh=orig['mesh'],mesh_sha=orig['mesh_sha'],archive=s['archive'],archive_sha=s['sha256'],literal=s['time'],st_ref=st,steady=1900000000,peak=2370000000)
 m.update(root=str(remote/target),wall=wall[i]);(root/'plan_recovery.json').write_text(json.dumps(m,indent=2)+'\n')
 (root/'worker_recovery.py').write_text(worker)
 old_job=(src/'job.sh').read_text(); env=old_job[old_job.index('export OMP_NUM_THREADS'):old_job.index('if [[ ${1-} == --login-preflight')];
 job='''#!/bin/bash
#$ -S /bin/bash
#$ -cwd
#$ -q hpc
#$ -pe mpi-48 48
#$ -N R501_REC_{name}
#$ -l m_mem_free=2G,h_rt={wall}:00:00
#$ -hard -l hostname=!(d24cepyc154*|d24cepyc159*|d24cepyc160*|d24cepyc161*|d24cepyc162*)
#$ -r n
#$ -o /dev/null
#$ -e /dev/null
set -eo pipefail
ROOT=$PWD
[[ $ROOT == {root} ]]
sha256sum -c config.sha256
{env}
export PYTHONDONTWRITEBYTECODE=1
if [[ ${{1-}} == --login-preflight ]]; then
  python3 -c 'import numpy,run_replica_segment,rolling_v4,publish_v5; print("PYTHON_PREFLIGHT_OK")'
  for cmd in pimpleFoam mpiexec postProcess; do p=$(command -v "$cmd"); libraries=$(ldd "$p"); [[ $libraries != *'not found'* ]]; done
  for f in {arm}/case/system/{{fvSchemes,fvSolution,decomposeParDict}} {run}/*/system/controlDict; do foamDictionary "$f" >/dev/null; done
  exit 0
fi
[[ ${{NSLOTS:?}} == 48 ]]
[[ $(awk 'NF>=2 {{s+=$2; h[$1]=1}} END{{print length(h),s}}' "${{PE_HOSTFILE:?}}") == '1 48' ]]
[[ -d ${{TMPDIR:?}} && -w $TMPDIR ]]
case $(findmnt -n -o SOURCE -T "$TMPDIR") in /dev/*) ;; *) exit 14;; esac
[[ $(df -B1 --output=avail "$TMPDIR" | awk 'NR==2 {{print $1}}') -ge 30000000000 ]]
export V5_JOB_SPOOL=$(mktemp -d "$TMPDIR/w2-v5.XXXXXX")
export W2_DEADLINE_MONOTONIC=$(python3 -c 'import time; print(time.monotonic()+{wall}*3600-180)')
export A3_EVIDENCE_ROOT="$ROOT" A3_FULL_ROOT_CAP={steady} W2_PEAK_ROOT_CAP={peak}
export W2_PROGRESS="$V5_JOB_SPOOL/progress.log"
python3 -u worker_recovery.py > "$V5_JOB_SPOOL/worker.log" 2>&1
'''.format(name=target.replace('/','_'),arm=arm,**m,env=env)
 (root/'job.sh').write_text(job)
 subprocess.run(['bash','-n',root/'job.sh'],check=True)
 for p in root.glob('*.py'):compile(p.read_text(),str(p),'exec')
 files=sorted(p for p in root.rglob('*') if p.is_file());(root/'config.sha256').write_text(''.join(f'{sha(p)}  {p.relative_to(root)}\n' for p in files))
 (root/'EXPERIMENT_CARD.md').write_text(f'# {target} · #10c08477\n\n① 按 v1.4 原判据恢复原运行，输入及原种子不变。\n② v5 低盘暂停发布与统计段滚动检查点；仅包装层。\n③ `{root}/config.sha256`，SHA-256 `{sha(root/"config.sha256")}`；publish_v5.py `{sha(root/"publish_v5.py")}`。\n④ {m["root"]}；CO-47724b70、#6af868a7；hpc 48 槽 {wall[i]}h；{m["literal"]}；作业号见原始提交回执。\n⑤ 按原冻结判据与续算拼接决定，末场完整且 SHA 可复核。上限稳态 {m["steady"]} B，峰值 {m["peak"]} B，提交门槛 479e9 B。\n')
 print(target,len(files),m['peak'],flush=True)
