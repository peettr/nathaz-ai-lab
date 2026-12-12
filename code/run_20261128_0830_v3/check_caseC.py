from pathlib import Path
import os,hashlib,time
r=Path(os.environ['CASEC_REMOTE_ROOT'])
print('WORKER_ACK',(r/'worker.started').exists(),'done',(r/'run.done').exists(),
      'failed',(r/'run.failed').exists(),'epoch',time.time(),flush=True)
for c in ('0D','1D','2D'):
 p=r/'evidence'/f'{c}.ack.json'
 z=r/'evidence'/f'{c}_result.zip'
 print(f'CASE_{c}_READY',p.exists() and z.exists(),flush=True)
for name in ('run.log','wrapper.log'):
 p=r/name
 if p.exists():
  with p.open('rb') as f:f.seek(max(0,p.stat().st_size-1200));content=f.read().decode('utf-8','replace')[-800:]
  print(name,'SIZE',p.stat().st_size,'TAIL',content,flush=True)
