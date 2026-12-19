"""Idempotent Colab-only stage and A4 controller; no data written to host."""
import os, pathlib, subprocess, sys, time, traceback
r=pathlib.Path('/content/l2631/d3')
r.mkdir(parents=True,exist_ok=True)
with (r/'a4.started').open('x') as f:f.write('started')
log=(r/'a4_controller.log').open('x')
code=r'''import os,pathlib,subprocess,sys,time,traceback
r=pathlib.Path('/content/l2631/d3')
def start(name,cmd,env=None):
    log=(r/(name+'.log')).open('x')
    p=subprocess.Popen(cmd,stdin=subprocess.DEVNULL,stdout=log,stderr=subprocess.STDOUT,env=env)
    print('START',name,p.pid,flush=True)
    return p,log
try:
    ps=[]
    ps.append(('stage',*start('a4_stage',['python','-u','/content/l2631/stage_weatherbench.py'])))
    ps.append(('embed',*start('a4_embed',['python','-u',str(r/'stage_embeddings.py')])))
    while any(p.poll() is None for _,p,_ in ps):
        print('STAGING_HEARTBEAT',time.time(),[(n,p.poll()) for n,p,_ in ps],flush=True)
        time.sleep(55)
    for n,p,f in ps:
        f.close()
        print('STAGING_EXIT',n,p.returncode,flush=True)
        if p.returncode:raise RuntimeError(n+' stage failed')
    assert pathlib.Path('/content/l2631/weatherbench/stage.done').exists()
    assert (r/'embeddings.done').exists()
    env=os.environ.copy();env['RCLONE_CONFIG']=str(r/'rclone.conf')
    cmd=['python','-u',str(r/'train_d3.py'),'--embed',str(r/'embeddings'),'--mismatch',str(r/'mismatch_v2.json'),'--out',str(r/'results'),'--drive','gdrive:colab_cache/L26.31/d3_eb75427c','--arms','A4','--seeds','11','23','37']
    p,f=start('a4_train',cmd,env)
    while p.poll() is None:
        print('TRAIN_HEARTBEAT',time.time(),flush=True)
        time.sleep(55)
    f.close();print('TRAIN_EXIT',p.returncode,flush=True)
    if p.returncode:raise RuntimeError('A4 training failed')
    assert all((r/'results'/('a4_seed%d_metrics.json'%s)).exists() for s in (11,23,37))
    assert all((r/'results'/('a4_seed%d_best.pt'%s)).exists() for s in (11,23,37))
    (r/'a4.done').write_text(str(time.time()))
    print('A4_DONE',flush=True)
except BaseException:
    traceback.print_exc()
    (r/'a4.failed').write_text(traceback.format_exc())
    raise
'''
subprocess.Popen([sys.executable,'-u','-c',code],stdin=subprocess.DEVNULL,stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
print('A4_CONTROLLER_STARTED')
