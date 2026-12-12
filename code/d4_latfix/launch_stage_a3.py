import subprocess,sys,pathlib
p=pathlib.Path('/content/d4_a3_stage.start')
with p.open('x') as f:f.write('started')
log=open('/content/d4_a3_stage.log','x')
proc=subprocess.Popen([sys.executable,'-u','/content/d4_a3/stage_weatherbench.py'],stdin=subprocess.DEVNULL,stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
print('STAGE_PID',proc.pid)
