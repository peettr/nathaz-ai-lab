import csv,hashlib,io,json,math,os,re,shutil,subprocess as sp,sys,time,zipfile,fcntl
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
P=Path(__file__).resolve().parent; OUT=P.parent
V3=OUT.parent/'voxfix_rerun_20261130_0837/batch23_f73ef7e0/v6/A/batchA_attempt_01_G4'
CASES={'A_dx2':'e13730b2dd824b1ea728995e240b91235dba71dcb7ead52b24e68d38abf390a5','A_dx4':'91b4500f79bf2f2c45cd93d208b917987554058b4982c9dc28ac0f14456c6080'}
FIELDS=('u','v','w','k','fluid'); G='./.local/bin/colab'; RATE=8; CAP=1.5
HOME=Path.home(); TAG='FIELD_STATUS '
SPOOL=HOME/'.hermes/profiles/researchos-uwind-luw/cache/scratch/caseA_fields_1dcd7007'

def sha(p):
 h=hashlib.sha256()
 with p.open('rb') as f:
  for b in iter(lambda:f.read(1<<22),b''):h.update(b)
 return h.hexdigest()
def digest(b):return hashlib.sha256(b).hexdigest()
def log(event,**kw):print(json.dumps(dict(epoch=time.time(),event=event,**kw)),flush=True)
def clean(s):return re.sub(r'(https?://[^\s?\'\"]+)\?[^\s\'\"]+',r'\1?[REDACTED]',s)
def cli(*args,conf=None,wait=20):
 p=sp.run([G,'--auth','oauth2',*(['--config',str(conf)] if conf else []),*map(str,args)],text=True,stdout=sp.PIPE,stderr=sp.STDOUT,timeout=max(1,wait))
 return p.returncode,clean(p.stdout)
def ok(*args,**kw):
 rc,s=cli(*args,**kw)
 if rc:raise RuntimeError((args[0],rc,s[-500:]))
 return s

def compare(c,z,d):
 name=c+'_pointvalues.csv'; prev=V3/(c+'_result.zip')
 assert sha(prev)==CASES[c]
 with zipfile.ZipFile(prev) as orig:
  assert orig.testzip() is None
  old=orig.read(name); assert digest(old)==json.loads(orig.read('extraction.json'))['csv_sha256']
 new=z.read(name)
 def rows(data):
  a=list(csv.DictReader(io.StringIO(data.decode()))); q={(r['kind'],r['point_id']):r for r in a}; assert len(a)==len(q)==186; return q
 a,b=rows(old),rows(new); assert a.keys()==b.keys()
 cols=('u_mean_mps','v_mean_mps','w_mean_mps','scalar_speed_mean_mps','vector_speed_mps'); mx={n:0. for n in cols}; deltas=[]; pts=[]
 for k,x in b.items():
  y=a[k]; assert all(float(x[n])==float(y[n]) for n in ('x_m','y_m','z_agl_m','sample_x_m','sample_y_m','sample_z_m','actual_agl_m'))
  u,v=[[float(r[n]) for n in cols[:4]] for r in (x,y)]; assert all(map(math.isfinite,u+v)); u.append(math.hypot(*u[:3]));v.append(math.hypot(*v[:3])); pts.append(dict(x,vector_speed_mps=u[-1]))
  out=dict(kind=k[0],point_id=k[1]);
  for n,i,j in zip(cols,u,v):out[n]=i-j;mx[n]=max(mx[n],abs(i-j))
  deltas.append(out)
 for suffix,rs in (('_S1.csv',pts),('_delta_vs_v3.csv',deltas)):
  with (d/(c+suffix)).open('x',newline='') as f:w=csv.DictWriter(f,rs[0]);w.writeheader();w.writerows(rs)
 (d/(c+'_comparison.json')).write_text(json.dumps(dict(points=186,v3_zip_sha256=CASES[c],v3_csv_sha256=digest(old),new_csv_sha256=digest(new),max_abs_mps=mx),indent=2)+'\n')

def collect(c,d,pull):
 name=c+'_result.zip'; zz=pull(name,d/name); ay=json.loads(pull(c+'.ack.json',d/(c+'.ack.json')).read_text()); side=pull(name+'.sha256',d/(name+'.sha256')).read_text(); h=sha(zz)
 assert h==side.split()[0]==ay['zip_sha256'] and ay['case']==c
 with zipfile.ZipFile(zz) as z:
  assert z.testzip() is None
  st=json.loads(z.read('case_status.json')); assert ay['ok']==st['ok']
  if not st['ok']:return h,False
  g=json.loads(z.read('production_geometry_gate.json')); reg=json.loads(z.read('production_registration.json')); ext=json.loads(z.read('extraction.json'))
  assert g['pass_all'] and reg['status']=='PASS' and digest(z.read('production_flags.u8'))==g['native_sha256']==reg['native_sha256']
  assert digest(z.read(c+'_pointvalues.csv'))==st['csv_sha256']==ext['csv_sha256']==ay['csv_sha256'] and digest(z.read(c+'_point_delta.csv'))==ext['delta_sha256']
  m=json.loads(z.read('field_manifest.json')); assert m['vtk_sha256']==ext['vtk_sha256'] and m['window']['samples']==550 and m['dtype']=='<f4'
  files=m['files']; assert set(files)=={f'dx{c[-1]}_{f}.npy.gz' for f in FIELDS}
  def part(ch):
   n=ch['name']; assert re.fullmatch(r'dx[24]_(?:u|v|w|k|fluid)\.npy\.gz\.\d{3}\.chunk',n)
   p=pull(n,d/n); assert p.stat().st_size==ch['bytes'] and sha(p)==ch['sha256']
  with ThreadPoolExecutor(5) as ex:list(ex.map(part,[ch for x in files.values() for ch in x['chunks']]))
  for n,x in files.items():
   p=d/n
   with p.open('xb') as f:
    for ch in x['chunks']:
     q=d/ch['name'];
     with q.open('rb') as b:shutil.copyfileobj(b,f,1<<22)
     q.unlink()
   assert p.stat().st_size==x['bytes']<10**9 and sha(p)==x['sha256']
  compare(c,z,d)
  (d/(c+'_field_manifest.json')).write_text(json.dumps(m,indent=2)+'\n')
 return h,True

def launcher(remote,cut,gpu):
 seal=json.loads((P/'SEAL.json').read_text()); src=(P/'worker_runtime.py').read_text(); exp=(P/'export3d.py').read_text()
 return f'''import hashlib,os,subprocess,sys,tarfile
from pathlib import Path
r=Path({remote!r}); r.mkdir(); (r/'owner').write_text('1dcd7007')
a=Path(str(r)+'.tar.gz'); assert hashlib.sha256(a.read_bytes()).hexdigest()=={seal['payload_A.tar.gz']!r}
with tarfile.open(a) as t:t.extractall(r,filter='data')
p=r/'payload'; assert hashlib.sha256((p/'worker.py').read_bytes()).hexdigest()=='70cf801c668c5e9615742e0ecc4e95f6bef12d139702fa24e7bb8f4a0d40029c'
for n,data,h in [('worker_runtime.py',{src!r},{seal['worker_runtime.py']!r}),('export3d.py',{exp!r},{seal['export3d.py']!r})]:
 assert hashlib.sha256(data.encode()).hexdigest()==h; (p/n).write_text(data)
if {gpu!r}!='FIXTURE':
 with (r/'run.log').open('x') as f:
  proc=subprocess.Popen([sys.executable,'-u',str(p/'worker_runtime.py'),str(r),str(p),str({cut!r}),'A'],env=dict(os.environ,LUW_EXPECT_GPU={gpu!r}),stdin=subprocess.DEVNULL,stdout=f,stderr=subprocess.STDOUT,start_new_session=True)
  (r/'worker.pid').write_text(str(proc.pid)); print('WORKER_PID',proc.pid)
'''

def rc_one(no,gpu,remaining):
 name=f'luw-1dcd7007-a-{no:02d}-{gpu.lower()}'; d=SPOOL/name; remote='/content/'+name
 view=ok('sessions'); assert name not in view
 d.mkdir(); (d/'.colab_owner').write_text('1dcd7007 '+name+'\n'); conf=d/'session.json'; conf.write_text('{}\n'); received={}; sent=set()
 start=time.time(); hard=start+remaining*3600/RATE; cut=hard-65
 assert cut-start>=590
 try: rc,s=cli('new','-s',name,'--gpu',gpu,conf=conf,wait=44)
 except sp.TimeoutExpired:rc,s=-1,'allocation timeout'
 (d/'allocation.log').write_text(s); log('allocation_return',name=name,rc=rc)
 if rc and re.search(r'\b(?:412|503|429)\b|Allocation refused|Service Unavailable|Precondition Failed|Backend rejected accelerator',s,re.I) and json.loads(conf.read_text())=={} and name not in ok('sessions'):
  return 'refused',0
 match=re.search(r'gpu-[a-z0-9]+-[a-z0-9-]+',conf.read_text()); assert match, 'ambiguous allocation; no duplicate or blind release'; endpoint=match.group(); log('owned',name=name,endpoint=endpoint,hard=hard,cut=cut)
 def rex(code,filename='exec.py',wait=18):
  p=d/filename;p.write_text(code);return ok('exec','-s',name,'-f',p,conf=conf,wait=min(wait,cut-time.time()))
 def pull(n,p):
  if p.is_file():return p
  t=p.with_suffix(p.suffix+'.partial')
  for trial in range(2):
   try:
    ok('download','-s',name,remote+'/evidence/'+n,t,conf=conf,wait=min(28,cut-time.time()));t.replace(p);return p
   except Exception:
    if trial or time.time()+5>=cut:raise
  raise AssertionError(n)
 try:
  (d/'launch_intent').touch(exist_ok=False)
  ok('upload','-s',name,P/'payload_A.tar.gz',remote+'.tar.gz',conf=conf,wait=min(25,cut-time.time()-545))
  assert cut-time.time()>545
  try: log('launch_return',out=rex(launcher(remote,cut,gpu),'launch.py')[-400:])
  except Exception as ex:log('launch_ambiguous',error=str(ex)[-350:])
  try:
   ka=sp.run([str(HOME/'bin/colab-keepalive'),'--config',str(conf),'-s',name,'--log',remote+'/run.log','--until-marker',remote+'/run.done','--pull',remote+'/run.log:'+str(d/'checkpoint.log'),'--max-hours','1','--no-remind','--detach'],text=True,stdout=sp.PIPE,stderr=sp.STDOUT,timeout=12)
   log('keepalive',rc=ka.returncode,out=clean(ka.stdout)[-450:]);
  except Exception as ex:log('keepalive_error',error=str(ex)[-350:])
  probe=f'''from pathlib import Path
import json
r=Path({remote!r})
print({TAG!r}+json.dumps(dict(pid=(r/'worker.pid').read_text() if (r/'worker.pid').exists() else None,ready=[k for k in {list(CASES)!r} if (r/'evidence'/f'{{k}}.ack.json').is_file()],terminal=[n for n in ('run.done','run.failed') if (r/n).is_file()])))
'''
  while time.time()+3<cut:
   try: st=json.loads(next(l[len(TAG):] for l in rex(probe,wait=16).splitlines() if l.startswith(TAG)))
   except Exception as ex:
    log('probe_retry',error=clean(str(ex))[-350:]);time.sleep(3);continue
   for c in st['ready']:
    if c not in received:
     try:received[c]=collect(c,d,pull);log('host_verified',case=c,ok=received[c][1],sha=received[c][0])
     except Exception as ex:
      log('handoff_failed',case=c,error=repr(ex)); continue
    if c in sent:continue
    try:
     rex(f'from pathlib import Path\np=Path({remote!r})/{(c+".host_ack")!r}\nt=p.with_suffix(".tmp");t.write_text({received[c][0]!r});t.replace(p)\n');sent.add(c)
    except Exception as ex:log('ack_reconcile_retry',case=c,error=str(ex)[-250:])
   if st['terminal'] and set(st['ready'])<=sent:
    n=st['terminal'][0]
    try:
     ok('download','-s',name,remote+'/'+n,d/n,conf=conf,wait=min(10,cut-time.time()))
     for info in ('device.log','build.log','device_compile.log'):
      if time.time()+10<cut:
       try:pull(info,d/info)
       except Exception as ex:log('diagnostics_pull',error=repr(ex))
     verdict=n=='run.done' and json.loads((d/n).read_text())=={'failed':[]} and sent==set(CASES) and all(x[1] for x in received.values());break
    except Exception as ex:log('terminal_retry',error=repr(ex))
   time.sleep(4)
  else:verdict=False
 except Exception as ex:
  log('controller_exception',error=repr(ex));verdict=False
  # Once launch may have reached the VM, never treat a caller exception as a release instruction.
  if (d/'launch.py').exists():
   while time.time()<cut:time.sleep(min(5,max(0,cut-time.time())))
 released=False
 for i in range(3):
  if time.time()+9>=hard:break
  try:cli('stop','-s',name,conf=conf,wait=min(12,hard-time.time()-6))
  except Exception as ex:log('stop_error',error=repr(ex))
  try:
   view=ok('sessions',wait=min(12,hard-time.time())); released=name not in view and endpoint not in view
   if released:break
  except Exception as ex:log('sessions_readback_error',error=repr(ex))
 end=time.time(); cu=(end-start)*RATE/3600; log('release',endpoint=endpoint,confirmed=released,CU_upper=cu)
 sp.run(['systemctl','--user','stop','colab-keepalive-'+name],timeout=12,check=False)
 o=sp.run([str(HOME/'bin/colab-orphans')],text=True,stdout=sp.PIPE,stderr=sp.STDOUT,timeout=25);assert released and o.returncode==0 and endpoint not in o.stdout and cu<=remaining, 'release or CU confirmation failed'
 if verdict:
  for p in sorted(d.iterdir()):
   if p.name.endswith(('.npy.gz','_S1.csv','_delta_vs_v3.csv','_comparison.json','_field_manifest.json')):
    q=OUT/p.name
    with p.open('rb') as src,q.open('xb') as dst:shutil.copyfileobj(src,dst,1<<22)
    assert sha(p)==sha(q)
 for p in sorted(d.iterdir()):
  if p.name.endswith(('_result.zip','.sha256','.ack.json','.log')) or p.name in ('run.done','run.failed'):
   target=P/name; target.mkdir(exist_ok=True)
   with p.open('rb') as src,(target/p.name).open('xb') as dst:shutil.copyfileobj(src,dst)
 return ('done' if verdict else 'failed'),cu

def main():
 with (P/'controller.lock').open('a') as lock:
  fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
  for n,h in json.loads((P/'SEAL.json').read_text()).items(): assert sha(P/n)==h,n
  with (P/'window.json').open('x') as f:win=time.time();json.dump(dict(start=win,end=win+28800),f)
  SPOOL.mkdir(exist_ok=False)
  spent=0.
  for i in range(1,25):
   for gpu in ('A100','G4'):
    if time.time()>=win+28800:return 2
    result,cu=rc_one(i,gpu,CAP-spent);spent+=cu;log('attempt_end',round=i,gpu=gpu,result=result,total_CU_upper=spent)
    if result!='refused':return 0 if result=='done' else 3
   when=min(win+28800,time.time()+1200)
   while time.time()<when:time.sleep(min(30,max(0,when-time.time())))
  return 2

if __name__=='__main__':raise SystemExit(main())
