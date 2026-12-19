import subprocess as sp,time,os,hashlib,zipfile,concurrent.futures,re
from pathlib import Path as P
os.chdir(P(__file__).resolve().parent);s='l2633-d18-18bbbd1f';src=P('../private');files=[src/'src.tar',P('worker.py'),*sorted(src.glob('block???'))];assert len(files)==25
def c(*args,t=45,glob=False):
 cmd=['colab','--auth','oauth2']+([] if glob else ['--config',str(P('private/session.json').resolve())]);v=sp.run(cmd+list(args),stdout=sp.PIPE,text=True,timeout=t);print(time.ctime(),args[0],v.stdout[-900:],flush=True);v.check_returncode();return v.stdout
assert s not in c('sessions',glob=True);c('usage',glob=True);owner=P('.colab_owner');owner.open('x').write('#18bbbd1f quick 4267d91a '+time.ctime());start=time.time();c('new','-s',s,'--gpu','L4',t=100)
def upload(f):
 assert time.time()-start<1450;c('upload','-s',s,str(f),'/content/'+f.name,t=190);print('OK',f,flush=True)
try:
 upload(owner);c('status','-s',s);c('usage',glob=True)
 with concurrent.futures.ThreadPoolExecutor(3) as pool:list(pool.map(upload,files))
 assert time.time()-start<1630
 v=c('exec','-s',s,'--timeout','620','-f','vm.py',t=650)
 c('download','-s',s,'/content/result.zip','result.zip',t=90);assert hashlib.sha256(P('result.zip').read_bytes()).hexdigest() in v
 with zipfile.ZipFile('result.zip') as z:
  assert z.testzip() is None
  for f in z.namelist():assert P(f).name==f and not P(f).exists();z.extract(f)
 print('CHECKED',z.namelist())
finally:
 c('stop','-s',s,t=90);print('seconds',time.time()-start,'estimate',(time.time()-start)*2.73/3600);assert s not in c('sessions');c('usage',glob=True)
