import pathlib, subprocess, sys
root=pathlib.Path('/content/d4_l4')
root.mkdir(exist_ok=True)
(root/'stage.start').open('x').write('started')
worker="import subprocess,pathlib,sys; p=pathlib.Path('/content/d4_l4'); r=subprocess.run([sys.executable,'-u',str(p/'stage_weatherbench.py')],stdin=subprocess.DEVNULL,stdout=(p/'stage.log').open('a'),stderr=subprocess.STDOUT); (p/'stage.exit').write_text(str(r.returncode)); (p/'stage.done').write_text('done') if r.returncode==0 else None"
with (root/'launcher.log').open('x') as log:
    proc=subprocess.Popen([sys.executable,'-c',worker],stdin=subprocess.DEVNULL,stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
print('STAGE_PID',proc.pid)
