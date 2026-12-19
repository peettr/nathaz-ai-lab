from pathlib import Path as P
import subprocess as sp, os,sys,time,math,re,signal,tarfile,hashlib,shutil,traceback
from collect import collect
class Guard:
 def __init__(self):self.i=self.bad=0; self.p=None;self.t=None;self.co=0
 def feed(self,s):
  if 'Courant Number' in s:
   a,b=map(float,re.search(r'mean:\s*(\S+)\s+max:\s*(\S+)',s).groups())
   if not all(map(math.isfinite,(a,b))):raise ValueError('Co nonfinite')
   self.co=max(self.co,b)
  if s.startswith('Time ='):self.p=None;self.t=float(s.split('=')[1].strip().rstrip('s'))
  if self.p is None and 'Solving for p,' in s:
   self.p=float(s.split('Initial residual =')[1].split(',')[0]);assert math.isfinite(self.p)
   self.bad=self.bad+1 if self.i>=50 and self.p>.5 else 0
   if self.bad>=20:raise ValueError('unstable p1')
  if s.startswith('ExecutionTime ='):
   assert self.p is not None;self.i+=1;return self.t

def send(src,name):
 size=sum(int(sp.check_output(['du','-sb',str(x)]).split()[0]) for x in (root,src))
 assert size<498000000 and sum(len(list(x.rglob('*'))) for x in (root,src))<480
 assert int(sp.check_output(['df','-B1','--output=avail','/groups/kareem']).split()[-1])>=450000000000
 dest=root/name;assert not dest.exists()
 if src.is_file():
  if name!='restart_160.tar.gz' and (size>320000000 or len(list(root.rglob('*')))>300):
   print('reserve final, skip',name);return False
  tmp=root/(name+'.part');assert not tmp.exists()
  shutil.copyfile(src,tmp);assert tmp.stat().st_size==src.stat().st_size and sha(tmp)==sha(src)
  assert int(sp.check_output(['df','-B1','--output=avail','/groups/kareem']).split()[-1])>=450000000000
  tmp.rename(dest)
 else:shutil.copytree(src,dest)
 assert sha(src)==sha(dest)
def sha(x):
 return {str(f.relative_to(x)):hashlib.sha256(f.read_bytes()).hexdigest() for f in ([x] if x.is_file() else x.rglob('*')) if f.is_file()}
def save(t,live):
 name='%g'%t; files=[]
 for rank in ranks:
  d=rank/name
  for f in ('U','phi','U_0','phi_0','p','uniform/time'):assert (d/f).stat().st_size>0,(d,f)
  assert 'deltaT0' in (d/'uniform/time').read_text();files.append(d)
  if not live or t==40:files.extend([rank/'constant/polyMesh',rank/'0'])
 if live:
  arc=P('restart_'+name+'.tar.gz')
  with tarfile.open(str(arc),'x:gz',compresslevel=1) as z:
   for f in files:z.add(str(f))
  if send(arc,arc.name) is not False:print('saved',name,sha(arc),flush=True)
def run(tag,start,end):
 live=tag=='main';os.chdir(home);P(tag).mkdir();os.chdir(tag);g=Guard();rc=99
 try:
  for x in ['0','constant','system']:shutil.copytree(home/x,x)
  if not live:
   d=P('system/controlDict');s=d.read_text().replace('endTime 160;',f'endTime {end};').replace('writeInterval 40;', 'writeInterval 0.002;')
   if start:s=s.replace('startTime 0;',f'startTime {start};')
   d.write_text(s)
  if start:
   for r in ranks:
    if n>1:shutil.copytree(home/'smoke'/r,r)
    else:
     for x in ('constant/polyMesh','0.002'):shutil.copytree(home/'smoke'/x,x)
  else:
   for cmd in [['blockMesh'],['checkMesh','-allTopology','-allGeometry']]+([['decomposePar']] if n>1 else []):
    with open(cmd[0]+'.log','wb') as log:sp.run(cmd,stdout=log,stderr=sp.STDOUT,check=True,timeout=90)
   text=P('checkMesh.log').read_text();assert 'Mesh OK' in text and re.search(r'cells:\s+141600\b',text)
  cmd=['mpirun','-np','2','pimpleFoam','-parallel'] if n>1 else ['pimpleFoam']
  tic=time.monotonic()
  proc=sp.Popen(['timeout','-k','15',str(max(1,int(deadline-time.monotonic())))]+cmd,stdout=sp.PIPE,stderr=sp.STDOUT,universal_newlines=True,start_new_session=True)
  try:
   with open('pimpleFoam.log','w') as log:
    for s in proc.stdout:
     log.write(s);t=g.feed(s)
     if t and g.i%50==0:assert int(sp.check_output(['du','-sb',str(home)]).split()[0])<5000000000
     if t and live and g.i%500==0:print('Time =',t,flush=True)
     if t in ((40,80,120,160) if live else (end,)):save(t,live)
   rc=proc.wait(timeout=30)
  finally:
   if proc.poll() is None:
    os.killpg(proc.pid,signal.SIGTERM)
    try:proc.wait(timeout=15)
    except sp.TimeoutExpired:os.killpg(proc.pid,signal.SIGKILL);proc.wait()
 except Exception:traceback.print_exc();rc=91
 finally:
  out=P('report');code=collect(out,rc,end);send(out,tag+'_report');print(tag,code,g.i,g.co,flush=True)
 assert not code and g.i and 0<g.co<=.8
 print('timing',tag,(time.monotonic()-tic)/g.i,'wall_s_per_step',flush=True)
 if live:assert (root/'restart_160.tar.gz').is_file()
 rows=[list(map(float,x.replace('(',' ').replace(')',' ').split())) for p in (out/'forces').rglob('forces.dat') for x in p.read_text().splitlines() if x.strip() and not x.startswith('#')]
 ts=[r[0] for r in rows if r[0]>start];assert len(ts)==g.i and ts[-1]==end and all(a<b for a,b in zip(ts,ts[1:])) and all(len(r)==13 and all(map(math.isfinite,r)) for r in rows)
 if not live:
  assert collect('negative',124,end)==124 and sha(P('negative/forces'))==sha(out/'forces');send(P('negative'),tag+'_negative')
if __name__=='__main__':
 home=P.cwd();root=P(sys.argv[1]);deadline=time.monotonic()+int(sys.argv[2]);n=int(os.environ['NSLOTS']);ranks=[P('processor%d'%j) for j in range(n)] if n>1 else [P('.')]
 run('smoke',0,.002);run('resume',.002,.004);run('main',0,160)
