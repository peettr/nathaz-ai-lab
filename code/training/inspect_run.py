import subprocess
x=subprocess.run(['python','-u','smoke.py'],cwd='/content/check',capture_output=True,text=True)
print(x.stdout,x.stderr,x.returncode)
