import os,tarfile,subprocess,hashlib
os.chdir('/content')
assert hashlib.sha256(open('pilot.tar','rb').read()).hexdigest()==open('expected.txt').read().strip()
for path in ['pilot.tar','private/raw.tar']:
 with tarfile.open(path) as f:f.extractall(filter='data')
subprocess.run(['python','-u','bench.py'],env=dict(os.environ,OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1'),check=True,timeout=330)
