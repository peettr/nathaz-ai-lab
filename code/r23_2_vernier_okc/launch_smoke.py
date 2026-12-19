import subprocess as s
from pathlib import Path
root=Path('/content/vernier_okc'); root.mkdir(exist_ok=True)
log=(root/'smoke.log').open('ab'); job=s.Popen(['nohup','timeout','--signal=TERM','--kill-after=20s','225m','bash','smoke_colab.sh'],cwd=root,stdout=log,stderr=s.STDOUT,stdin=s.DEVNULL,start_new_session=True)
print(job.pid)
