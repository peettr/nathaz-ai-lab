import subprocess,sys,tarfile,io,json,hashlib,time
from pathlib import Path as P
assert P.cwd()==P('/content');P('pilot.lock').touch(exist_ok=False)
assert hashlib.sha256(P('src.tar').read_bytes()).hexdigest()=='4cb6d7353419832af41fd35087bfa81d4c19acea093344ee9a6be9a7327d6ea1'
b=b''.join(p.read_bytes() for p in sorted(P().glob('block[0-9][0-9][0-9]')));assert hashlib.sha256(b).hexdigest()=='df5eba06cf9e85c0d49d7cc213a4f794809e9fd551b899a15a9dbfbabfbd08fb'
with tarfile.open('src.tar') as t:t.extractall(filter='data')
files=set()
for r in json.load(open('rows.json')):files.update((r['path'],r['cache'],str(P(r['path']).with_suffix('.json'))))
# geometry filenames are frame only
files={s for s in files if not s.endswith('.json')}|{str(P(r['path']).with_name(r['frame']+'.json')) for r in json.load(open('rows.json'))};assert len(files)==3762
with tarfile.open(fileobj=io.BytesIO(b)) as t:t.extractall(members=[t.getmember(s) for s in sorted(files)],filter='data')
del b,t
p=subprocess.Popen(['bash','-c','OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 timeout --signal=TERM '+str(int(DEADLINE-time.time()+100))+'s python3 -u run19.py '+str(DEADLINE)+'; rc=$?; echo exit=$rc; echo $rc > pilot.done'],stdin=subprocess.DEVNULL,stdout=open('pilot.log','x'),stderr=subprocess.STDOUT,start_new_session=True);print('LAUNCHED',p.pid)
