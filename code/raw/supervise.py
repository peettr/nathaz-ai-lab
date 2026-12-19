import os,signal,shutil,subprocess,time,traceback,sys
from pathlib import Path as P
root=P.cwd(); assert root==P('/groups/kareem/[用户]/R50_1_hairpin_v3_ae469e73')
def gate(n=0):
 assert time.time()<float(os.environ["UNTIL"]) and shutil.disk_usage('/groups/kareem').free>=int(os.environ["FLOOR"])+n
 assert sum(x.stat().st_size for x in root.iterdir())+n<=99900000
def put(name,data):
 gate(len(data));(root/name).open('xb').write(data)
os.environ.update(PUBLISH=str(root),PNG_CAP='90000000')
gate(); (root/'started.log').open('x').write(str((os.uname().nodename,os.environ['JOB_ID'],time.ctime())))
rc=1;log=None
try:
 assert os.environ['NSLOTS']=='48'
 subprocess.run(['sha256sum','-c','SHA256SUMS'],check=True)
 tmp=P(os.environ['TMPDIR']).resolve(strict=True);assert not str(tmp).startswith(('/groups','/users')) and shutil.disk_usage(tmp).free>=30000000000
 work=tmp/'desc';work.mkdir();log=work/'run.log'
 for f in ['config.json','worker.sh','prepare.py','render.py']:shutil.copyfile(root/f,work/f)
 with log.open('xb') as f:
  subprocess.run(['df','-B1',str(tmp)],stdout=f,check=True)
  p=subprocess.Popen(['bash','worker.sh'],cwd=work,stdout=f,stderr=-2,start_new_session=True)
  try:
   while p.poll() is None:
    gate();time.sleep(3)
  finally:
   if p.poll() is None:os.killpg(p.pid,signal.SIGTERM);p.wait(timeout=10)
 assert p.returncode==0 and len(list(root.glob('*.png')))==24
 rc=0
except BaseException:
 err=traceback.format_exc().encode()[-32000:]
else:err=b''
data=b''
if log and log.exists():
 with log.open('rb') as f:
  f.seek(max(log.stat().st_size-7500000,0));data=f.read()
put('run.log',data+err);put('run.exitcode',('%d\n'%rc).encode());sys.exit(rc)
