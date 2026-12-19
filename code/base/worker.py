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
 assert size<1998000000 and sum(len(list(x.rglob('*'))) for x in (root,src))<380
 assert int(sp.check_output(['df','-B1','--output=avail','/groups/kareem']).split()[-1])>=450000000000
 dest=root/name;assert not dest.exists()
 if src.is_file():
  assert size<=1900000000
  tmp=root/(name+'.part');assert not tmp.exists()
  shutil.copyfile(src,tmp);assert tmp.stat().st_size==src.stat().st_size and sha(tmp)==sha(src)
  assert int(sp.check_output(['df','-B1','--output=avail','/groups/kareem']).split()[-1])>=450000000000
  tmp.rename(dest)
 else:shutil.copytree(src,dest)
 assert sha(src)==sha(dest)
def sha(x):
 return {str(f.relative_to(x)):hashlib.sha256(f.read_bytes()).hexdigest() for f in ([x] if x.is_file() else x.rglob('*')) if f.is_file()}
source=P('/groups/kareem/[用户]/L26_29_P8_1214c')
force=P('postProcessing/forces/160/forces.dat')
def rows(f):
 a=[list(map(float,x.replace('(',' ').replace(')',' ').split())) for x in f.read_text().splitlines() if x.strip() and not x.startswith('#')]
 assert a and all(len(x)==13 and all(map(math.isfinite,x)) for x in a)
 assert all(0<y[0]-x[0]<=.00400001 for x,y in zip(a,a[1:]))
 return a
def snapshot(t):
 fs=[]
 for rank in ranks:
  d=rank/str(t)
  for f in ('U','U_0','p','phi','phi_0','uniform/time'):
   q=d/f;st=q.stat()
   if not st.st_size:raise ValueError(str(q))
   fs.append((q,st.st_size,st.st_mtime_ns))
  m=dict(re.findall(r'(?m)^(value|deltaT0|deltaT)\s+([^;]+);',(d/'uniform/time').read_text()))
  if float(m['value'])!=float(t) and abs(float(m['value'])-float(t))>1e-8 or not all(0<float(m[k])<=.00400001 for k in ('deltaT','deltaT0')):raise ValueError(m)
 return fs
def restore():
 for stamp in (40,160):
  with tarfile.open(str(home/('restart_%d.tar.gz'%stamp))) as z:
   for m in z:
    q=P(m.name)
    assert not q.is_absolute() and '..' not in q.parts and (m.isdir() or m.isfile())
    if m.isfile() and q.parts[0] in ('processor0','processor1') and q.parts[1] in (('constant','0') if stamp==40 else ('160',)):
     q.parent.mkdir(exist_ok=True,parents=True)
     with q.open('xb') as dest:shutil.copyfileobj(z.extractfile(m),dest)
 snapshot(160)
 for r in ranks:
  for f in ('0/U','0/p','constant/polyMesh/points','constant/polyMesh/cellProcAddressing'):assert (r/f).stat().st_size

def package():
 times=sorted((float(x.name),x.name) for x in ranks[0].iterdir() if x.name[0].isdigit() and float(x.name)>=160)
 print('times',times);assert len(times)>=64
 with open('packages.sha256','x') as out:
  for i,(t,name) in enumerate(times[:64]):
   assert abs(t-(160+i/64/.16425))<1e-7,(t,i)
   files=snapshot(name);arc=P('phase_%02d.tar.gz'%i)
   with tarfile.open(str(arc),'w:gz',compresslevel=1) as z:
    for f,_,_ in files:z.add(str(f))
   with tarfile.open(str(arc)) as z:assert [(m.name,m.size) for m in z]==[(str(f),n) for f,n,_ in files]
   send(arc,arc.name);print(sha(arc)['.']+'  '+arc.name,file=out,flush=True)
   print('phase',i,name,arc.stat().st_size,flush=True)
   assert int(sp.check_output(['du','-sb','.']).split()[0])<11000000000
 return [x[1] for x in times[:64]]
def run():
 g=Guard();rc=99;end=166.088280061
 try:
  for line in P('source.sha256').read_text().splitlines():
   h,path=line.split();q=P(path);shutil.copyfile(q,q.name);assert sha(P(q.name))['.']==h
  restore()
  for rank in ranks:
   path=rank/"160/uniform/time";text=path.read_text();path.write_text(re.sub(r"(?m)^beginTime\s+[^;]+;","beginTime 160;",text))
  cmd=['mpirun','-np','2','pimpleFoam','-parallel'] if n>1 else ['pimpleFoam']
  tic=time.monotonic()
  proc=sp.Popen(['timeout','-k','15',str(max(1,int(deadline-time.monotonic())))]+cmd,stdout=sp.PIPE,stderr=sp.STDOUT,universal_newlines=True,start_new_session=True)
  try:
   with open('pimpleFoam.log','w') as log:
    for s in proc.stdout:
     log.write(s);t=g.feed(s)
     if t and g.i%50==0:assert int(sp.check_output(['du','-sb',str(home)]).split()[0])<11000000000
     if t and g.i%100==0:print('Time =',t,flush=True)
   rc=proc.wait(timeout=30)
  finally:
   if proc.poll() is None:
    os.killpg(proc.pid,signal.SIGTERM)
    try:proc.wait(timeout=15)
    except sp.TimeoutExpired:os.killpg(proc.pid,signal.SIGKILL);proc.wait()
  if rc==0:
   a=rows(force);end=g.t;assert abs(end-166.088280061)<1e-7 and len(a)==g.i+1 and a[0][0]==160 and a[-1][0]==end and 0<g.co<=.8
   names=package()
   with open('roi.log','w') as log:sp.run(['python3','-B','roi.py']+names,stdout=log,stderr=sp.STDOUT,timeout=550,check=True)
 except Exception:traceback.print_exc();rc=91
 finally:
  out=P('report');code=collect(out,rc,end)
  for name in ('packages.sha256','roi.npz'):
   if P(name).exists():shutil.copyfile(name,out/name)
  send(out,'report');print('base',code,g.i,g.co,flush=True)
 assert not code
if __name__=='__main__':
 home=P.cwd();root=P(sys.argv[1]);deadline=time.monotonic()+int(sys.argv[2]);n=int(os.environ['NSLOTS']);assert n==2 and __debug__
 ranks=[P('processor0'),P('processor1')]
 sp.run(['sha256sum','-c',str(home/'source.sha256')],cwd=str(home),check=True)
 run()
