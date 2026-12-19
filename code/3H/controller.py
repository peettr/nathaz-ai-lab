OLD_GATE="        assert 'A100' in (ev/'device.log').read_text()"
NEW_GATE="        names=(ev/'device.log').read_text()\n        expected=os.environ['LUW_EXPECT_GPU']\n        assert (expected=='A100' and 'A100' in names) or (expected=='G4' and 'RTX PRO 6000' in names and 'Blackwell' in names), (expected,names)"
WORKER_SHA='70cf801c668c5e9615742e0ecc4e95f6bef12d139702fa24e7bb8f4a0d40029c'
RUNTIME_SHA='7e02faa1a385381870de0f93d781b5ebf5f2586c8577859493ffe4c6125a34fe'
import json, os, re, pathlib as pl, shutil, subprocess as sp, time, hashlib, zipfile, fcntl
from pathlib import Path
P=Path(__file__).resolve().parent
ARCH=Path((P/'archive_path').read_text().strip())
GROUP=os.environ['VOXFIX_BATCH']; C={'3H': ('BG_3H',), 'A': ('A_dx2', 'A_dx4')}[GROUP]; RATE=8.0; CAP=3.5; NEED={'3H': 1330, 'A': 1340}[GROUP]
PLAN=json.loads((P/'payload/MANIFEST.json').read_text())
LO=P/f'controller_{GROUP}.log'; G='./.local/bin/colab'; ORPHANS=Path.home()/'bin/colab-orphans'; KA=Path.home()/'bin/colab-keepalive'

def sha(p):
 h=hashlib.sha256()
 with p.open('rb') as f:
  for b in iter(lambda:f.read(1<<20),b''): h.update(b)
 return h.hexdigest()
def log(e,**k):
 with LO.open('a') as f:f.write(json.dumps(dict(event=e,epoch=time.time(),**k))+'\n')
def cli(*a,conf=None,timeout=35):
 cmd=[G,'--auth','oauth2']+(['--config',str(conf)] if conf else [])+list(map(str,a))
 p=sp.run(cmd,capture_output=True,text=True,timeout=timeout)
 s=redact(p.stdout+'\n'+p.stderr)
 log('cli',op=a[0],rc=p.returncode,out=s[-600:]);return p.returncode,s
def ok(*a,**kw):
 rc,s=cli(*a,**kw)
 if rc: raise RuntimeError((a[0],s[-500:]))
 return s
def sync(r):
 dest=ARCH/r.name
 for p in [*r.glob('*_result.zip*'),*r.glob('*.ack.json'),*r.glob('*.host_ack'),*r.glob('run.*'),*r.glob('*.log')]:
  for i in range(3):
   try:
    dest.mkdir(parents=True,exist_ok=True); q=dest/p.name
    if q.exists():assert sha(p)==sha(q)
    else:
     with p.open('rb') as a,q.open('xb') as b:shutil.copyfileobj(a,b)
    break
   except OSError as exc:log('archive_sync_retry',file=p.name,error=str(exc));time.sleep(5)
   except Exception as exc:log('archive_sync_mismatch',file=p.name,error=str(exc));break

def redact(s):
 s=re.sub(r'(https?://[^\s?\"\']+)\?[^\s\"\']+',r'\1?[REDACTED]',s)
 return re.sub(r'colab-runtime-proxy-token=[已隐去]','colab-runtime-proxy-token=[已隐去]',s)

def save(p,d):
 t=p.with_suffix('.tmp');t.write_text(json.dumps(d)+'\n');os.replace(t,p)

def global_read(until):
 while time.time()<until:
  try:return ok('sessions',timeout=18)
  except Exception as ex:log('global_probe_retry',error=redact(str(ex))[-400:]);time.sleep(8)
 raise TimeoutError('global sessions not verified by reconciliation deadline')

def session(idx,gpu,remaining,window_end):
 name=f'luw-vox-v6-53d2fdfd-b{GROUP.lower()}-{idx:02d}-{gpu.lower()}'
 r=P/f'batch{GROUP}_attempt_{idx:02d}_{gpu}'; conf=r/'session.json'; state=r/'owned.json'; receipt=r/'outcome.json'
 remote='/content/'+name; acked={}; sent=set(); final=None; has_worker=False
 if receipt.exists():
  q=json.loads(receipt.read_text());return q['outcome'],q['cu']
 if not r.exists():
  view=global_read(window_end);assert name not in view
  if time.time()>=window_end:return 'expired',0.
  r.mkdir();conf.write_text('{}\n')
  (r/'.colab_owner').write_text('#53d2fdfd '+name+'\n')
  started_call=time.time();hard=started_call+remaining/RATE*3600
  save(r/'allocation.json',dict(started_call=started_call,hard=hard,gpu=gpu,name=name))
  try:rc,s=cli('new','-s',name,'--gpu',gpu,conf=conf,timeout=100)
  except Exception as ex:rc,s=-1,redact(str(ex))
  if rc:
   refused=re.search(r'(?<!\d)(503|412|429)(?!\d)|Service Unavailable|Allocation refused|Precondition Failed|Backend rejected accelerator',s,re.I)
   if refused and name not in global_read(max(window_end,time.time()+120)) and json.loads(conf.read_text())=={}:
    save(receipt,dict(outcome='refused',cu=0));return 'refused',0.
   log('ambiguous_new',name=name,error=s[-550:])
  else:log('new_returned',name=name,gpu=gpu)
 if not state.exists():
  alloc=json.loads((r/'allocation.json').read_text());started_call,hard=alloc['started_call'],alloc['hard']
  m=re.search(r'gpu-[a-z0-9]+-[a-z0-9-]+',conf.read_text());endpoint=m.group(0) if m else None
  if not endpoint:
   view=global_read(time.time()+120)
   if name not in view and json.loads(conf.read_text())=={}:
    raise RuntimeError(f'ambiguous allocation without endpoint: {name}; no repeat')
   raise RuntimeError(f'owned endpoint could not be resolved: {name}; no repeat')
  created=time.time();save(state,dict(endpoint=endpoint,created=created,watch=created+900,started_call=started_call,hard=hard))
 q=json.loads(state.read_text());endpoint,created,watch,started_call,hard=[q[k] for k in ('endpoint','created','watch','started_call','hard')]
 cut=hard-75
 log('owned',name=name,endpoint=endpoint,gpu_requested=gpu,creation_observed_epoch=created,hard=hard,worker_cut=cut)
 code=r/'exec.py'
 def rex(text,timeout=30):
  code.write_text(text);return ok('exec','-s',name,'-f',code,conf=conf,timeout=timeout)
 def status():
  text=rex(f"from pathlib import Path\nimport json\nr=Path({remote!r})\nprint('CASEC_STATUS '+json.dumps(dict(started=(r/'worker.started').exists(),ready=[c for c in {C!r} if (r/'evidence'/f'{{c}}.ack.json').is_file()],terminal=[n for n in ('run.done','run.failed') if (r/n).is_file()])))")
  return json.loads(next(x[len('CASEC_STATUS '):] for x in text.splitlines() if x.startswith('CASEC_STATUS ')))
 def pull(path,timeout=30):
  p=r/path.split('/')[-1]; t=p.with_suffix(p.suffix+'.partial');ok('download','-s',name,remote+'/'+path,t,conf=conf,timeout=timeout);os.replace(t,p);return p
 try:
  bundle_sha=sha(P/f'payload_{GROUP}.tar.gz')
  launch=f'''from pathlib import Path
import hashlib, tarfile, subprocess,sys,os
r=Path({remote!r}); r.mkdir(exist_ok=False)
(r/'owner').write_text('#53d2fdfd '+{name!r})
a=Path(str(r)+'.tar.gz'); assert hashlib.sha256(a.read_bytes()).hexdigest()=={bundle_sha!r}
with tarfile.open(a) as t: t.extractall(r,filter='data')
w=r/'payload/worker.py'; original=w.read_bytes(); assert hashlib.sha256(original).hexdigest()=={WORKER_SHA!r}
needle={OLD_GATE!r}; updated=original.decode(); assert updated.count(needle)==1
runtime=w.with_name('worker_runtime_v6.py'); runtime.write_text(updated.replace(needle,{NEW_GATE!r},1)); assert hashlib.sha256(runtime.read_bytes()).hexdigest()=={RUNTIME_SHA!r}
f=(r/'run.log').open('x')
p=subprocess.Popen([sys.executable,'-u',str(runtime),str(r),str(r/'payload'),{str(cut)!r},{GROUP!r}],env=dict(os.environ,LUW_EXPECT_GPU={gpu!r}),stdin=subprocess.DEVNULL,stdout=f,stderr=subprocess.STDOUT,start_new_session=True)
print('CASEC_LAUNCHED',p.pid)
'''
  # The runtime root is exclusive and launch is never blindly replayed.
  if not (r/'launch.intent').exists():
   while time.time()<min(watch,cut):
    margin=cut-time.time()-(NEED+35)
    log('controller_budget',margin_s=margin,rate_upper=RATE)
    if margin<=0:break
    try:ok('upload','-s',name,P/f'payload_{GROUP}.tar.gz',remote+'.tar.gz',conf=conf,timeout=min(45,max(1,margin+30)));break
    except Exception as ex:log('upload_retry',error=redact(str(ex))[-400:]);time.sleep(4)
   else:margin=0
   if margin>0 and cut-time.time()>NEED:
    (r/'launch.intent').touch(exist_ok=False)
    try:rex(launch,35)
    except Exception as exc:log('launch_ambiguous',error=redact(str(exc))[-350:])
  if (r/'launch.intent').exists():
   try:
    keep=sp.run([str(KA),'--config',str(conf),'-s',name,'--log',remote+'/run.log','--until-marker',remote+'/run.done','--pull',remote+'/run.log:'+str(r/'remote_progress.log'),'--max-hours','1','--no-remind','--detach'],capture_output=True,text=True,timeout=20)
    log('keepalive',rc=keep.returncode)
   except Exception as exc:log('keepalive_error_manual_exec_poll_continues',error=redact(str(exc)))
  while time.time()<cut:
   if not has_worker and not (r/'worker.observed').exists() and time.time()>=watch:break
   try:
    st=status();has_worker=has_worker or st['started'] or (r/'worker.observed').exists()
    if has_worker:(r/'worker.observed').touch()
    for c in st['ready']:
     if c not in acked:
      if time.time()+55>=cut:break
      z=pull(f'evidence/{c}_result.zip'); side=pull(f'evidence/{z.name}.sha256'); a=pull(f'evidence/{c}.ack.json'); s=json.loads(a.read_text()); h=sha(z)
      assert h==side.read_text().split()[0]==s['zip_sha256'] and s['case']==c
      with zipfile.ZipFile(z) as f:
       assert f.testzip() is None
       js=json.loads(f.read('case_status.json'));assert js['ok']==s['ok']
       if s['ok']:
        data=f.read(f'{c}_pointvalues.csv'); assert len(data.splitlines())==PLAN['cases'][c]['points']+1 and hashlib.sha256(data).hexdigest()==s['csv_sha256']
        g=json.loads(f.read('production_geometry_gate.json')); meta=json.loads(f.read('extraction.json')); assert g['pass_all'] and meta['points']==PLAN['cases'][c]['points'] and json.loads(f.read('production_registration.json'))['status']=='PASS' and hashlib.sha256(f.read(f'{c}_point_delta.csv')).hexdigest()==meta['delta_sha256']
        assert hashlib.sha256(f.read('production_flags.u8')).hexdigest()==g['native_sha256']
      acked[c]=(h,s['ok']);log('host_verified_case',case=c,ok=s['ok'],sha=h)
     if c in sent:continue
     h,_=acked[c]; rex(f"from pathlib import Path\np=Path({remote!r})/{(c+'.host_ack')!r}\nt=p.with_suffix('.tmp');t.write_text({h!r});t.replace(p)",15); (r/f'{c}.host_ack').write_text(h+'\n'); sent.add(c)
    if st['terminal'] and set(st['ready'])<=sent and (st['terminal'][0]!='run.done' or sent==set(C)):
     final=st['terminal'][0];pull(final,15);break
   except Exception as exc:log('probe_or_handoff_retry',error=redact(repr(exc))[-450:])
   time.sleep(8)
  if not has_worker:log('worker_ack_not_observed',watchdog_epoch=watch,cap_cut=cut)
  if time.time()+23<cut and (r/'launch.intent').exists():
   try:
    for n in ('device.log','device_compile.log','build.log'):
     if time.time()+16>=cut:break
     try:pull('evidence/'+n,10)
     except Exception as ex:log('build_pull_error',file=n,error=repr(ex))
   except Exception as ex:log('build_pull_error',error=repr(ex))
 finally:
  released=False
  for i in range(3):
   if i and time.time()+18>=hard:break
   try:cli('stop','-s',name,conf=conf,timeout=18)
   except Exception as ex:log('stop_error',error=repr(ex))
   try:
    view=ok('sessions',timeout=16);released=bool(endpoint) and endpoint not in view and name not in view
    if released:break
   except Exception as ex:log('release_check_error',error=repr(ex))
  end=time.time(); dt=end-created; upper=(end-started_call)*RATE/3600
  log('stop_reconciled',name=name,endpoint=endpoint,released=released,creation_epoch=created,stop_confirmed_epoch=end,CU_since_creation_observed=dt*RATE/3600,CU_upper=upper)
  try:sp.run(['systemctl','--user','stop','colab-keepalive-'+name],timeout=12,check=False)
  except Exception as ex:log('keepalive_stop_error',error=redact(str(ex)))
  orphan_ok=False
  try:
   orphan=sp.run([str(ORPHANS)],capture_output=True,text=True,timeout=30);orphan_ok=orphan.returncode==0 and endpoint not in orphan.stdout;log('colab_orphans',rc=orphan.returncode,out=redact(orphan.stdout)[-1000:],owned_endpoint_absent=orphan_ok)
  except Exception as ex:log('orphans_error',error=redact(str(ex)))
  sync(r)
  if released and orphan_ok:(r/'released').touch()
  else:raise RuntimeError('owned endpoint not confirmed released; do not allocate again')
 outcome=('watchdog' if not has_worker and not (r/'worker.observed').exists() else
          'done' if final=='run.done' and sent==set(C) and all(v[1] for v in acked.values()) else 'failed')
 save(receipt,dict(outcome=outcome,cu=upper));return outcome,upper

def main():
 lock=(P/'controller.lock').open('a'); fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
 assert all(sha(P/f)==h for f,h in json.loads((P/'PREFLIGHT_SEAL.json').read_text()).items())
 win=P/'window.json'; used=0.
 if not win.exists():save(win,dict(start=time.time()))
 end=json.loads(win.read_text())['start']+28800
 for i in range(1,26):
  pause=P/f'round_{i-1:02d}.json'
  if pause.exists():
   next_at=json.loads(pause.read_text())['next_at']
   while time.time()<min(next_at,end):time.sleep(min(30,max(0.01,min(next_at,end)-time.time())))
  for gpu in ('A100','G4'):
   r=P/f'batch{GROUP}_attempt_{i:02d}_{gpu}'
   if not r.exists() and time.time()>=end:return 1
   left=(CAP-used)/RATE*3600
   log('preallocation_budget',seconds_available=left,seconds_required=NEED+110,margin_s=left-(NEED+110),gpu=gpu,round=i)
   if not r.exists() and left<=NEED+110:
    log('budget_cannot_fit_retry',remaining_seconds=left);return 3
   outcome,spent=session(i,gpu,CAP-used,end);used+=spent
   log('attempt_terminal',gpu=gpu,round=i,outcome=outcome,total_CU_upper=used)
   if outcome=='done':return 0
   if outcome in ('failed','expired'):return 2
   if outcome=='watchdog':break
  p=P/f'round_{i:02d}.json'
  if not p.exists():save(p,dict(next_at=time.time()+1200))
 return 1
if __name__=='__main__':
 try: rc=main()
 finally:
  for attempt in P.glob(f'batch{GROUP}_attempt_*'):sync(attempt)
  for i in range(3):
   try:
    target=ARCH/f'controller_{GROUP}_terminal.log'
    if not target.exists():
     with LO.open('rb') as a,target.open('xb') as b:shutil.copyfileobj(a,b)
    break
   except OSError as exc:log('terminal_sync_retry',error=str(exc));time.sleep(5)
 raise SystemExit(rc)
