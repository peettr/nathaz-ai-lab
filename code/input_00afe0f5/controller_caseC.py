import json, os, re, pathlib as pl, shutil, subprocess as sp, time, hashlib, zipfile, fcntl
from pathlib import Path
P=Path(__file__).resolve().parent
ARCH=Path((P/'archive_path').read_text().strip())
C=('0D','1D','2D'); RATE=6.81; CAP=2.0
LO=P/'controller.log'; G='colab'; ORPHANS=Path.home()/'bin/colab-orphans'; KA=Path.home()/'bin/colab-keepalive'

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
 s=re.sub(r'colab-runtime-proxy-token=[已隐去]','colab-runtime-proxy-token=[已隐去]',p.stdout+'\n'+p.stderr)
 log('cli',op=a[0],rc=p.returncode,out=s[-600:]);return p.returncode,s
def ok(*a,**kw):
 rc,s=cli(*a,**kw)
 if rc: raise RuntimeError((a[0],s[-500:]))
 return s
def sync(r):
 dest=ARCH/r.name
 for p in [*r.glob('*_result.zip*'),*r.glob('*.ack.json'),*r.glob('run.*'),*r.glob('build.log')]:
  for i in range(3):
   try:
    dest.mkdir(parents=True,exist_ok=True); q=dest/p.name
    if q.exists():assert sha(p)==sha(q)
    else:
     with p.open('rb') as a,q.open('xb') as b:shutil.copyfileobj(a,b)
    break
   except OSError as exc:log('archive_sync_retry',file=p.name,error=str(exc));time.sleep(5)
   except Exception as exc:log('archive_sync_mismatch',file=p.name,error=str(exc));break

def session(idx,remaining):
 name=f'luw-casec-v2-00af-{idx:02d}'; r=P/f'attempt_{idx:02d}';r.mkdir(); conf=r/'session.json';conf.write_text('{}\n')
 remote='/content/'+name; acked={}; final=None; has_worker=False; started_call=time.time();deadline0=started_call+remaining/RATE*3600
 view=ok('sessions');assert name not in view
 (r/'allocation.pending').touch(exist_ok=False)
 (r/'.colab_owner').write_text('#00afe0f5 '+name+'\n')
 rc,s=cli('new','-s',name,'--gpu','A100',conf=conf,timeout=100)
 if rc:
  if re.search(r'503|Service Unavailable|412|Allocation refused|Precondition Failed',s,re.I) and name not in ok('sessions') and json.loads(conf.read_text())=={}:
   (r/'refused').touch();return 'refused',0.
  raise RuntimeError('ambiguous allocation: no repeat')
 created=time.time(); m=re.search(r'gpu-a100-[a-z0-9-]+',conf.read_text()); endpoint=m.group(0) if m else None
 hard=deadline0; cut=hard-75; watch=created+900
 log('owned',name=name,endpoint=endpoint,creation_epoch=created,hard=hard,worker_cut=cut)
 code=r/'exec.py'
 def rex(text,timeout=30):
  code.write_text(text);return ok('exec','-s',name,'-f',code,conf=conf,timeout=timeout)
 def status():
  text=rex(f"from pathlib import Path\nimport json\nr=Path({remote!r})\nprint('CASEC_STATUS '+json.dumps(dict(started=(r/'worker.started').exists(),ready=[c for c in {C!r} if (r/'evidence'/f'{{c}}.ack.json').is_file()],terminal=[n for n in ('run.done','run.failed') if (r/n).is_file()])))")
  return json.loads(next(x[len('CASEC_STATUS '):] for x in text.splitlines() if x.startswith('CASEC_STATUS ')))
 def pull(path,timeout=30):
  p=r/path.split('/')[-1]; t=p.with_suffix(p.suffix+'.partial');ok('download','-s',name,remote+'/'+path,t,conf=conf,timeout=timeout);os.replace(t,p);return p
 try:
  # Three 105 s run/transfer slots, plus fixed build and release allowances.
  margin=cut-time.time()-(125+315+55+80)
  log('controller_budget',margin_s=margin,rate_nominal=5.4,rate_upper=RATE); assert margin>0
  ok('upload','-s',name,P/'payload.tar.gz',remote+'.tar.gz',conf=conf,timeout=75)
  bundle_sha=sha(P/'payload.tar.gz')
  launch=f'''from pathlib import Path
import hashlib, tarfile, subprocess,sys,os
r=Path({remote!r}); r.mkdir(exist_ok=False)
(r/'owner').write_text('#00afe0f5 '+{name!r})
a=Path(str(r)+'.tar.gz'); assert hashlib.sha256(a.read_bytes()).hexdigest()=={bundle_sha!r}
with tarfile.open(a) as t: t.extractall(r,filter='data')
f=(r/'run.log').open('x')
p=subprocess.Popen([sys.executable,'-u',str(r/'payload/remote_caseC.py'),str(r),str(r/'payload'),{str(cut)!r}],stdin=subprocess.DEVNULL,stdout=f,stderr=subprocess.STDOUT,start_new_session=True)
print('CASEC_LAUNCHED',p.pid)
'''
  launch_time=time.time()
  try:rex(launch,40)
  except Exception as exc:log('launch_ambiguous',error=str(exc)[-350:])
  try:
   keep=sp.run([str(KA),'--config',str(conf),'-s',name,'--log',remote+'/run.log','--until-marker',remote+'/run.done','--pull',remote+'/run.log:'+str(r/'remote_progress.log'),'--max-hours','1','--no-remind','--detach'],capture_output=True,text=True,timeout=35)
   log('keepalive',rc=keep.returncode)
  except Exception as exc:log('keepalive_error_manual_exec_poll_continues',error=repr(exc))
  while time.time()<cut:
   if not has_worker and time.time()>=watch:break
   try:
    st=status();has_worker=has_worker or st['started']
    for c in st['ready']:
     if c not in acked:
      if time.time()+55>=cut:break
      z=pull(f'evidence/{c}_result.zip'); side=pull(f'evidence/{z.name}.sha256'); a=pull(f'evidence/{c}.ack.json'); s=json.loads(a.read_text()); h=sha(z)
      assert h==side.read_text().split()[0]==s['zip_sha256'] and s['case']==c
      with zipfile.ZipFile(z) as f:
       assert f.testzip() is None
       js=json.loads(f.read('case_status.json'));assert js['ok']==s['ok']
       if s['ok']:
        data=f.read(f'caseC_{c}_pointvalues.csv'); assert len(data.splitlines())==121 and hashlib.sha256(data).hexdigest()==s['csv_sha256']
        g=json.loads(f.read('production_geometry_gate.json')); meta=json.loads(f.read('extraction.json')); assert g['pass_all'] and meta['point_count']==120
        assert hashlib.sha256(f.read('production_flags.u8')).hexdigest()==g['native_sha256']
      acked[c]=(h,s['ok']);log('host_verified_case',case=c,ok=s['ok'],sha=h)
     h,_=acked[c]; rex(f"from pathlib import Path\np=Path({remote!r})/{(c+'.host_ack')!r}\nt=p.with_suffix('.tmp');t.write_text({h!r});t.replace(p)",15)
    if st['terminal'] and set(st['ready'])<=acked.keys():
     final=st['terminal'][0];pull(final,15);break
   except Exception as exc:log('probe_or_handoff_retry',error=repr(exc)[-450:])
   time.sleep(8)
  if not has_worker:log('worker_ack_not_observed',watchdog_epoch=watch,cap_cut=cut)
  if final and time.time()+23<hard:
   try:pull('evidence/build.log',15)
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
  log('stop_reconciled',name=name,endpoint=endpoint,released=released,creation_epoch=created,stop_confirmed_epoch=end,CU_estimate=dt*5.4/3600,CU_upper=upper)
  sp.run(['systemctl','--user','stop','colab-keepalive-'+name],timeout=12,check=False)
  orphan=sp.run([str(ORPHANS)],capture_output=True,text=True,timeout=30);log('colab_orphans',rc=orphan.returncode,out=orphan.stdout[-1000:])
  sync(r)
  if released:(r/'released').touch()
  else:raise RuntimeError('owned endpoint not confirmed released; do not allocate again')
 if not has_worker and not acked:return 'watchdog',upper
 return ('done' if final=='run.done' and set(acked)==set(C) and all(v[1] for v in acked.values()) else 'failed'),upper

def main():
 lock=(P/'controller.lock').open('a'); fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
 prior=sorted(P.glob('attempt_*'))
 # Resume only from a definite refusal. A stale allocation marker is not authority to replay.
 if any(not (r/'refused').exists() for r in prior):raise RuntimeError('prior allocation may be live or terminal; reconcile; no auto replay')
 win=P/'window_epoch'
 if not win.exists():win.write_text(str(time.time()))
 start=float(win.read_text()); used=0.
 for i in range(len(prior)+1,13):
  when=start+(i-1)*1200
  if time.time()>=start+14400:break
  if when>time.time():time.sleep(when-time.time())
  if (CAP-used)/RATE*3600 < 720:raise RuntimeError('remaining budget cannot fit three cases')
  outcome,spent=session(i,CAP-used);used+=spent; log('attempt_terminal',outcome=outcome,total_CU_upper=used)
  if outcome=='done':return 0
  if outcome=='failed':return 2
 return 1
if __name__=='__main__':
 try: rc=main()
 finally:
  for attempt in P.glob('attempt_*'):sync(attempt)
  for i in range(3):
   try:
    target=ARCH/'controller_terminal.log'
    if not target.exists():
     with LO.open('rb') as a,target.open('xb') as b:shutil.copyfileobj(a,b)
    break
   except OSError as exc:log('terminal_sync_retry',error=str(exc));time.sleep(5)
 raise SystemExit(rc)
