import os,signal,shutil,subprocess,time,traceback,sys
from pathlib import Path as P
root=P.cwd(); assert root==P('/groups/kareem/[用户]/R50_1_vortex_672f4916_main')
def gate(n=0):
 assert time.time()<float(os.environ["UNTIL"]) and shutil.disk_usage('/groups/kareem').free>=int(os.environ["FLOOR"])+n
 assert sum(x.stat().st_size for x in root.iterdir())+n<=199900000
def put(name,data):
 gate(len(data));(root/name).open('xb').write(data)
os.environ.update(PUBLISH=str(root),PNG_CAP='190000000')
gate(); (root/'started.log').open('x').write(str((os.uname().nodename,os.environ['JOB_ID'],time.ctime())))
rc=1;log=None
try:
 assert os.environ['NSLOTS']=='16'
 subprocess.run(['sha256sum','-c','SHA256SUMS'],check=True)
 tmp=P(os.environ['TMPDIR']).resolve(strict=True);assert not str(tmp).startswith(('/groups','/users')) and shutil.disk_usage(tmp).free>=30000000000
 work=tmp/'desc';work.mkdir();log=work/'run.log'
 for f in ['config.json','worker.sh','prepare.py','panel.py','render.py']:shutil.copyfile(root/f,work/f)
 with log.open('xb') as f:
  subprocess.run(['df','-B1',str(tmp)],stdout=f,check=True)
  p=subprocess.Popen(['bash','worker.sh'],cwd=work,stdout=f,stderr=-2,start_new_session=True)
  try:
   while p.poll() is None:
    gate();time.sleep(3)
  finally:
   if p.poll() is None:os.killpg(p.pid,signal.SIGTERM);p.wait(timeout=10)
 names=[g+'_'+s for g in ['W2c','W2-10','W2-20'] for s in ['vortex.png','slice.png']];files=[work/'out'/n for n in names if (work/'out'/n).is_file()]
 assert sum(x.stat().st_size for x in files)+sum(x.stat().st_size for x in root.glob('*.png'))<=int(os.environ['PNG_CAP'])
 for x in files:put(x.name,x.read_bytes())
 assert p.returncode==0 and len(files)==6 and len(list(root.glob("*.png")))==18
 rc=0
except BaseException:
 err=traceback.format_exc().encode()[-32000:]
else:err=b''
data=b''
if log and log.exists():
 with log.open('rb') as f:
  f.seek(max(log.stat().st_size-7500000,0));data=f.read()
put('run.log',data+err);put('run.exitcode',('%d\n'%rc).encode());sys.exit(rc)
