import subprocess,sys,tarfile,io,json,hashlib,time
from pathlib import Path as P
assert P.cwd()==P('/content');P('pilot.lock').touch(exist_ok=False)
assert hashlib.sha256(P('src.tar').read_bytes()).hexdigest()=='4f123d6c16c41877ec5cd441eda80dbded5110ff9dabbc8e1cb12eb0d67749ff'
b=b''.join(p.read_bytes() for p in sorted(P().glob('block[0-9][0-9][0-9]')));assert hashlib.sha256(b).hexdigest()=='df5eba06cf9e85c0d49d7cc213a4f794809e9fd551b899a15a9dbfbabfbd08fb'
with tarfile.open('src.tar') as t:t.extractall(filter='data')
files=set()
for r in json.load(open('rows.json')):files.update((r['path'],r['cache'],str(P(r['path']).with_suffix('.json'))))
# geometry filenames are frame only
files={s for s in files if not s.endswith('.json')}|{str(P(r['path']).with_name(r['frame']+'.json')) for r in json.load(open('rows.json'))};assert len(files)==3762
with tarfile.open(fileobj=io.BytesIO(b)) as t:t.extractall(members=[t.getmember(s) for s in sorted(files)],filter='data')
del b,t
import zipfile,os
with open('run.log','x') as log:
 try:print('exit',subprocess.run(['python3','-u','worker.py'],env=dict(os.environ,OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1'),stdout=log,stderr=subprocess.STDOUT,timeout=490).returncode)
 except subprocess.TimeoutExpired:print('timeout')
with zipfile.ZipFile('result.zip','x',compression=8) as z:
 for f in ['scan.csv','top20.csv','rankings.csv','summary.csv','modes.csv','steps.jsonl','run.log']:
  if P(f).exists():z.write(f)
print('HASH',hashlib.sha256(P('result.zip').read_bytes()).hexdigest());print(P('run.log').read_text()[-600:])
