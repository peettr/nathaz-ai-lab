import hashlib,json,os,shutil,subprocess as sp,sys,time,tarfile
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
    publish('run.started',os.environ['JOB_ID']+'\n')
    unpack(m['mesh'],m['mesh_sha'],mesh,[f'{r}/{k}' for r in ranks for k in ('constant','0')]); unpack(m['archive'],m['archive_sha'],init,[f"{r}/{m['literal']}" for r in ranks])
    if m['phase']=='discard20':
        run(m['run']+'/discard20_01',init,root/'discard20.tar',steady-8_000_000); final=root/'discard20.tar'
    else:
        if m['phase']=='chain':
            ar=spool/'discard5.tar'; info=run(m['run']+'/discard5_01',init,ar,2_000_000_000); t=info['time']; unpack(ar,None,hand,[f'{r}/{t}' for r in ranks]);
            with tarfile.open(ar) as tf:
                audit=json.load(tf.extractfile('perturb.log'))
            if audit['seed']!=m['seed'] or not 0<audit['modified_cells']<=audit['total_cells']: raise RuntimeError('perturbation audit mismatch')
            publish('perturbation.json',json.dumps(audit)+'\n')
        else: hand=init
        final=root/'read1.tar'; run(m['run']+'/read1_01',hand,final,steady-8_000_000,True)
    h=hashlib.sha256()
    with final.open('rb') as f:
        for b in iter(lambda:f.read(4<<20),b''):h.update(b)
    publish('archive.sha256',h.hexdigest()+'  '+final.name+'\n'); rc=0; reason='complete'
except Exception as e: reason=str(e)[:2000]; print(reason,flush=True)
finally:
    publish('recovery.status.json',json.dumps({'reason':reason,'rc':rc,'node':os.uname().nodename})+'\n')
    publish('run.exitcode',str(rc)+'\n')
    while pub.pending and time.monotonic()<deadline-30:
        pub.flush()
        if pub.pending:time.sleep(min(60,max(1,deadline-30-time.monotonic())))
sys.exit(rc)
