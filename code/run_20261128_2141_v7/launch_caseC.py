from pathlib import Path
import os,subprocess,time
root=Path(os.environ['CASEC_REMOTE_ROOT'])
assert not root.exists(), root
root.mkdir()
(root/'owner').write_text('delegation #8e009251 / researchos-uwind-luw\n')
(root/'deadline_epoch').write_text(os.environ['CASEC_DEADLINE_EPOCH'])
(root/'run.log').write_text('launcher '+time.strftime('%Y-%m-%d %H:%M:%S %z')+'\n')
f=(root/'wrapper.log').open('x')
p=subprocess.Popen(['python3','-u','/content/remote_caseC.py'],
   env={**os.environ,'CASEC_REMOTE_ROOT':str(root),'PYTHONPATH':'/content'},
   stdin=subprocess.DEVNULL,stdout=f,stderr=subprocess.STDOUT,start_new_session=True)
print('LAUNCHED',p.pid,'ROOT',root,flush=True)
