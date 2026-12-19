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
 assert size<296000000 and sum(len(list(x.rglob('*'))) for x in (root,src))<275
 assert int(sp.check_output(['df','-B1','--output=avail','/groups/kareem']).split()[-1])>=450000000000
 dest=root/name;assert not dest.exists()
 if src.is_file():
  if name!='restart_160.tar.gz' and (size>140000000 or len(list(root.rglob('*')))>150):
   print('reserve final, skip',name);return False
  tmp=root/(name+'.part');assert not tmp.exists()
  shutil.copyfile(src,tmp);assert tmp.stat().st_size==src.stat().st_size and sha(tmp)==sha(src)
  assert int(sp.check_output(['df','-B1','--output=avail','/groups/kareem']).split()[-1])>=450000000000
  tmp.rename(dest)
 else:shutil.copytree(src,dest)
 assert sha(src)==sha(dest)
def sha(x):
 return {str(f.relative_to(x)):hashlib.sha256(f.read_bytes()).hexdigest() for f in ([x] if x.is_file() else x.rglob('*')) if f.is_file()}
source=P('/groups/kareem/[用户]/L26_29_P8_1214c')
force=P('postProcessing/forces/80/forces.dat')
def rows(f):
 a=[list(map(float,x.replace('(',' ').replace(')',' ').split())) for x in f.read_text().splitlines() if x.strip() and not x.startswith('#')]
 assert a and all(len(x)==13 and all(map(math.isfinite,x)) for x in a)
 assert all(0<y[0]-x[0]<=.00400001 for x,y in zip(a,a[1:]))
 return a
def gate(a):
 assert len(a)>=51 and a[0][0]==80
 err=[]
 for x,y in zip(ref,a[:51]):
  assert x[0]==y[0],(x[0],y[0])
  for j in (1,2):
   u=x[j]+x[j+3];v=y[j]+y[j+3]
   err.append((abs(v-u)/abs(u) if u else (0 if v==0 else math.inf),x[0],j))
 assert len(err)==102
 print('max relative error,time,component',max(err),flush=True)
 if not max(err)[0]<1e-6:raise ValueError('restart mismatch')
def snapshot(t):
 fs=[]
 for rank in ranks:
  d=rank/str(t)
  for f in ('U','U_0','p','phi','phi_0','uniform/time'):
   q=d/f;st=q.stat()
   if not st.st_size:raise ValueError(str(q))
   fs.append((q,st.st_size,st.st_mtime_ns))
  m=dict(re.findall(r'(?m)^(value|deltaT0|deltaT)\s+([^;]+);',(d/'uniform/time').read_text()))
  if float(m['value'])!=t or not all(0<float(m[k])<=.00400001 for k in ('deltaT','deltaT0')):raise ValueError(m)
 return fs
def stable(t,limit=90,interval=1):
 until=time.monotonic()+limit;prev=None;matches=0
 while time.monotonic()<until:
  try:
   now=snapshot(t);matches=matches+1 if now==prev else 0;prev=now
   if matches>=2:return now
  except (OSError,ValueError,KeyError):prev=None;matches=0
  time.sleep(interval)
 raise TimeoutError(t)
def save(t):
 fs=stable(t);arc=P('restart_%d.tar.gz'%t)
 with tarfile.open(str(arc),'w:gz',compresslevel=1) as z:
  for f,_,_ in fs:z.add(str(f))
 assert snapshot(t)==fs
 with tarfile.open(str(arc)) as z:assert [(m.name,m.size) for m in z]==[(str(f),n) for f,n,_ in fs]
 if send(arc,arc.name) is not False:print('saved',t,sha(arc),flush=True)
def restore():
 for stamp in (40,80):
  with tarfile.open(str(source/('restart_%d.tar.gz'%stamp))) as z:
   for m in z:
    q=P(m.name)
    assert not q.is_absolute() and '..' not in q.parts and (m.isdir() or m.isfile())
    if m.isfile() and q.parts[0] in ('processor0','processor1') and q.parts[1] in (('constant','0') if stamp==40 else ('80',)):
     q.parent.mkdir(exist_ok=True,parents=True)
     with q.open('xb') as dest:shutil.copyfileobj(z.extractfile(m),dest)
 snapshot(80)
 for r in ranks:
  for f in ('0/U','0/p','constant/polyMesh/points','constant/polyMesh/cellProcAddressing'):assert (r/f).stat().st_size

def run(tag,end):
 live=tag=='main';os.chdir(home);P(tag).mkdir();os.chdir(tag);g=Guard();rc=99
 try:
  for x in ['0','constant','system']:shutil.copytree(home/x,x)
  restore()
  if not live:
   d=P('system/controlDict');d.write_text(d.read_text().replace('endTime 160;','endTime 80.2;'))
  cmd=['mpirun','-np','2','pimpleFoam','-parallel'] if n>1 else ['pimpleFoam']
  tic=time.monotonic()
  proc=sp.Popen(['timeout','-k','15',str(max(1,int(deadline-time.monotonic())))]+cmd,stdout=sp.PIPE,stderr=sp.STDOUT,universal_newlines=True,start_new_session=True)
  try:
   with open('pimpleFoam.log','w') as log:
    for s in proc.stdout:
     log.write(s);t=g.feed(s)
     if t and g.i%50==0:assert int(sp.check_output(['du','-sb',str(home)]).split()[0])<5000000000
     if t and live and g.i%500==0:print('Time =',t,flush=True)
     if t and live and g.i==50:gate(rows(force))
     if live and t==120:
      try:save(120)
      except Exception:traceback.print_exc();print('defer 120 until MPI exit')
   rc=proc.wait(timeout=30)
  finally:
   if proc.poll() is None:
    os.killpg(proc.pid,signal.SIGTERM)
    try:proc.wait(timeout=15)
    except sp.TimeoutExpired:os.killpg(proc.pid,signal.SIGKILL);proc.wait()
  if rc==0:
   a=rows(force);gate(a);assert len(a)==g.i+1 and a[-1][0]==end and 0<g.co<=.8
   if live:
    save(160)
    if not (root/'restart_120.tar.gz').exists():
     try:save(120)
     except Exception:traceback.print_exc()
    merged=[x for x in old if x[0]<80]+a
    with open('joined.dat','x') as f:
     print('# CRC 1954657 t<80 + continuation t>=80; raw forces.dat columns',file=f)
     for x in merged:print(*x,file=f)
    assert rows(P('joined.dat'))==merged
 except Exception:traceback.print_exc();rc=91
 finally:
  if live and rc and g.t and g.t>=120 and not (root/'restart_120.tar.gz').exists():
   try:save(120)
   except Exception:traceback.print_exc()
  out=P('report');code=collect(out,rc,end)
  if not code and live:shutil.copyfile('joined.dat',out/'joined.dat')
  send(out,tag+'_report');print(tag,code,g.i,g.co,flush=True)
 assert not code
if __name__=='__main__':
 home=P.cwd();root=P(sys.argv[1]);deadline=time.monotonic()+int(sys.argv[2]);n=int(os.environ['NSLOTS']);assert n==2 and __debug__
 ranks=[P('processor0'),P('processor1')]
 sp.run(['sha256sum','-c',str(home/'source.sha256')],cwd=str(source),check=True)
 old=rows(source/'main_report/forces/0/forces.dat');ref=[x for x in old if x[0]>=80][:51];assert len(ref)==51 and ref[-1][0]==80.2
 run('probe',80.2)
 run('main',160)
