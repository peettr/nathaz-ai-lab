import os,sys,subprocess as sp,time,concurrent.futures
from pathlib import Path as P
os.chdir(P(__file__).resolve().parent);s='l2633-f19-49fb1169';state=str(P('private/session.json').resolve());files=[P('private/src.tar'),*sorted(P('../private').glob('block???'))];assert len(files)==24
def c(*args,t=50,glob=False):
 cmd=['colab','--auth','oauth2']+([] if glob else ['--config',state]);v=sp.run(cmd+list(args),stdout=sp.PIPE,text=True,timeout=t);print(time.ctime(),args[0],v.stdout[-800:],flush=True);v.check_returncode();return v.stdout
start=1797231017
cmd=[str(P.home()/'bin/colab-keepalive'),'--config',state,'-s',s,'--log','/content/pilot.log','--until-marker','/content/pilot.done','--every','90','--pull-every','3','--keep','100','--pull','/content/latest.pt:'+str(P('private/snap.pt').resolve()),'--max-hours','4.8','--expect-hours','3.6','--stop-when-done','--final-pull-max-min','4']
for pat in ['pilot.*','A.json','B.json','C.jsonl','formal*','training.freeze.json','latest.pt']:cmd+=['--final-pull','/content/'+pat+':'+str(P('private/final').resolve())]
try:rc=sp.run(cmd,timeout=max(1,17000-(time.time()-start))).returncode
except sp.TimeoutExpired:c('stop','-s',s);rc=124
print('KEEPER',rc,'elapsed',time.time()-start,'CU estimate',1.44+(time.time()-start)*2.73/3600);c('sessions');c('usage',glob=True);sys.exit(rc)
