import subprocess,tarfile
with tarfile.open('/content/prep.tar') as t:t.extractall('/content/check',filter='data')
subprocess.run(['python','-u','smoke.py'],cwd='/content/check',check=True)
