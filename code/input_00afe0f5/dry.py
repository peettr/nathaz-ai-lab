import os,shutil,sys,time,json,hashlib,subprocess,zipfile
from pathlib import Path
p=Path(__file__).resolve().parent
for bad in (False,True):
 r=p/('dry_bad' if bad else 'dry_good');r.mkdir(); pay=r/'payload';shutil.copytree(p/'payload',pay)
 log=r/'worker.log'; end=time.time()+2/6.81*3600-180
 with log.open('x') as f:
  w=subprocess.Popen([sys.executable,str(pay/'remote_caseC.py'),str(r),str(pay),str(end),'--stub-solver',f'{sys.executable} {p / "stub.py"}'],env={**os.environ,'BAD_MASK':str(int(bad))},stdout=f,stderr=subprocess.STDOUT)
  for c in ('0D','1D','2D'):
   e=r/'evidence'; a=e/f'{c}.ack.json'; cutoff=time.time()+30
   while not a.exists() and w.poll() is None and time.time()<cutoff:time.sleep(.1)
   if not a.exists():break
   s=json.loads(a.read_text());assert s['ok']==(not bad or c!='1D'),s
   z=e/f'{c}_result.zip'; h=hashlib.sha256(z.read_bytes()).hexdigest(); assert h==s['zip_sha256']==(e/(z.name+'.sha256')).read_text().split()[0]
   with zipfile.ZipFile(z) as zz:
    assert zz.testzip() is None
    g=json.loads(zz.read('production_geometry_gate.json'));sl=zz.read('solver.log'); assert bool(g['pass_all'])==s['ok']
    if not s['ok']: assert b'STUB_ADVANCE' not in sl and s['solver_rc']==2
    else: assert len(zz.read(f'caseC_{c}_pointvalues.csv').splitlines())==121
   (r/f'{c}.host_ack').write_text(h);print('VERIFIED',bad,c,s['ok'],h,flush=True)
  rc=w.wait(timeout=45)
  assert rc==int(bad),(rc,log.read_text())
  assert (r/('run.failed' if bad else 'run.done')).is_file()
 print('WORKER_EXIT',rc,log,flush=True)
