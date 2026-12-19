import os,sys,subprocess as sp,time,concurrent.futures
from pathlib import Path as P
os.chdir(P(__file__).resolve().parent);s='l2633-a22-a1b8ff58';state=str(P('private/a22_0538/session.json').resolve());files=[P('private/src.tar'),*sorted(P('../private').glob('block???'))];assert len(files)==24
def c(*args,t=50,glob=False):
 cmd=['colab','--auth','oauth2']+([] if glob else ['--config',state]);v=sp.run(cmd+list(args),stdout=sp.PIPE,text=True,timeout=t);print(time.ctime(),args[0],v.stdout[-800:],flush=True);v.check_returncode();return v.stdout
owner=P("private/a22_0538/.colab_owner")
assert owner.read_text().startswith("#a1b8ff58 quick 4267d91a ")
assert not P(state).exists() and not P("private/a22_0538/start.py").exists() and not list(P("private/a22_0538/final").iterdir())
assert "L4" not in c("sessions",glob=True);c("usage",glob=True)
start=time.time(); P("private/a22_0538/claim0538").open("x").write(str(start));c("new","-s",s,"--gpu","L4",t=100)
def upload(f):
 assert time.time()-start<1800;c('upload','-s',s,str(f),'/content/'+f.name,t=190);print('OK',f,flush=True)
try:
 assert P(state).stat().st_size;upload(owner);c('status','-s',s);c('usage',glob=True)
 with concurrent.futures.ThreadPoolExecutor(3) as pool:list(pool.map(upload,files))
 with open('private/a22_0538/start.py','x') as f:f.write('DEADLINE='+str(int(start+29800))+'\n'+P('vm.py').read_text())
except Exception:
 c('stop','-s',s);c('sessions');raise
try:assert 'LAUNCHED' in c('exec','-s',s,'--timeout','180','-f','private/a22_0538/start.py',t=210)
except Exception:
 print('UNCERTAIN_LAUNCH_NO_RETRY');raise
cmd=[str(P.home()/'bin/colab-keepalive'),'--config',state,'-s',s,'--log','/content/pilot.log','--until-marker','/content/pilot.done','--every','90','--pull-every','3','--keep','160','--max-total-mb','550','--ctx',os.environ['RC_DELEGATE_CTX'],'--pull','/content/latest.pt:'+str(P('private/a22_0538/snap.pt').resolve()),'--max-hours','8.7','--expect-hours','7.8','--stop-when-done','--final-pull-max-min','4']
for pat in ['pilot.*','evidence.sha','*.pt','*.json']:cmd+=['--final-pull','/content/'+pat+':'+str(P('private/a22_0538/final').resolve())]
try:rc=sp.run(cmd,timeout=max(1,30500-(time.time()-start))).returncode
except sp.TimeoutExpired:c('stop','-s',s);rc=124
print('KEEPER',rc,'elapsed',time.time()-start,'CU estimate',5.415+0.461+(time.time()-start)*2.73/3600);c('sessions');c('usage',glob=True);sys.exit(rc)
