from pathlib import Path
import subprocess,shutil
shutil.copytree('/content/check','/content/v3')
shutil.copyfile('/content/new.py','/content/v3/forcing.py')
x=subprocess.run(['python','-u','smoke.py'],cwd='/content/v3',capture_output=True,text=True)
print(x.stdout,x.stderr,x.returncode)
