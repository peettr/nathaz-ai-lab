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

def sha(x):
 return {str(f.relative_to(x)):hashlib.sha256(f.read_bytes()).hexdigest() for f in ([x] if x.is_file() else x.rglob('*')) if f.is_file()}
def rows(f):
 a=[list(map(float,x.replace('(',' ').replace(')',' ').split())) for x in f.read_text().splitlines() if x.strip() and not x.startswith('#')]
 assert a and all(len(x)==13 and all(map(math.isfinite,x)) for x in a)
 assert all(0<y[0]-x[0]<=.00400001 for x,y in zip(a,a[1:]))
 return a
from flux import perturb
from roi import get
import numpy as np, json, judge
from concurrent.futures import ProcessPoolExecutor,as_completed
base=P('/groups/kareem/[用户]/L26_29_S1_base_1215a')
def digest(f):return hashlib.sha256(f.read_bytes()).hexdigest()
def prepare(k):
 for name in ('system','constant','0'):shutil.copytree(home/name,name)
 i=(54+k)%64;arc='phase_%02d.tar.gz'%i;shutil.copyfile(base/arc,arc)
 assert digest(P(arc))==hashes[arc]
 for file in (home/'restart_40.tar.gz',P(arc)):
  with tarfile.open(str(file)) as z:
   for m in z:
    q=P(m.name);assert not q.is_absolute() and '..' not in q.parts and (m.isdir() or m.isfile())
    if not m.isfile() or q.parts[0] not in ('processor0','processor1'):continue
    if file.name==arc:
     assert abs(float(q.parts[1])-160-i/64/.16425)<1e-7
     q=P(q.parts[0],'100',*q.parts[2:])
    elif q.parts[1] not in ('constant','0'):continue
    q.parent.mkdir(exist_ok=True,parents=True)
    with q.open('xb') as dest:shutil.copyfileobj(z.extractfile(m),dest)
 qs=[]
 for rank in ranks:
  path=rank/'100/uniform/time';text=path.read_text()
  for key,val in [('beginTime','100'),('value','100'),('name','"100"')]:text=re.sub('(?m)^'+key+r'\s+[^;]+;',key+' '+val+';',text)
  path.write_text(text);print(text[-330:])
  X,q=perturb(rank,'100');qs.append(q)
 assert np.max(abs(qs[0]+qs[1]))<1e-10
 with np.load(home/'basis.npz') as z:
  idx=z['index'];B=z['B'];ref=z['ux'][i//1]
  assert np.max(abs(get('100','U',3)[idx,0]-ref))<1e-9
 return B,idx

def observe(t,B,idx):
 for j in range(60):
  try:
   x=get(t,'vorticity',3)[idx,2];return B@x
  except (OSError,AssertionError,ValueError):time.sleep(.1)
 raise ValueError(t)

def one(k):
 wd=home/('a%02d'%k);wd.mkdir();os.chdir(wd);g=Guard();rc=99;tic=time.monotonic();data=[]
 try:
  with open('setup.log','w') as f:
   import contextlib
   with contextlib.redirect_stdout(f):B,idx=prepare(k)
  cmd=['timeout','-k','15',str(max(1,int(deadline-time.monotonic()))),'mpirun','-launcher','fork','-np','2','pimpleFoam','-parallel']
  proc=sp.Popen(cmd,stdout=sp.PIPE,stderr=sp.STDOUT,universal_newlines=True,start_new_session=True)
  try:
   with open('pimpleFoam.log','w') as log:
    for line in proc.stdout:
     log.write(line);t=g.feed(line)
     if t is None:continue
     if g.i%100==0:
      assert int(sp.check_output(['du','-sb',str(home)]).split()[0])<10800000000
      if k==0:print('Time =',t-100,flush=True)
     j=round((t-100)*10)
     if (j==51 or 140<=j<=210) and abs(t-100-j/10)<1e-7:
      name=next(d.name for d in ranks[0].iterdir() if d.name[0].isdigit() and abs(float(d.name)-t)<1e-7)
      data.append([j/10,*observe(name,B,idx)])
   rc=proc.wait(timeout=35)
  finally:
   if proc.poll() is None:
    os.killpg(proc.pid,signal.SIGTERM)
    try:proc.wait(timeout=15)
    except sp.TimeoutExpired:os.killpg(proc.pid,signal.SIGKILL);proc.wait()
  if rc==0:
   a=np.array(rows(P('postProcessing/forces/100/forces.dat')));assert len(a)==g.i+1 and a[0,0]==100 and a[-1,0]==121 and g.co<=.8
   assert [round(x[0]*10) for x in data]==[51]+list(range(140,211))
   d=np.array(data);r=judge.response(d[:,0],np.linalg.norm(d[:,1:],axis=1));cl=20*(a[:,2]+a[:,5]);peaks=[judge.peak(a[:,0]-100,cl,.323580,T,1) for T in (3/.16425,21)]
   P('metrics.json').write_text(json.dumps(dict(index=k,R=r,dCl=peaks,Co=g.co,steps=g.i),allow_nan=False))
 except Exception:P('error.log').write_text(traceback.format_exc());rc=91
 finally:
  out=P('report');code=collect(out,rc,121);np.savetxt(out/'pod.csv',data,delimiter=',',header='tau,a2,a3')
  if P('metrics.json').exists():shutil.copyfile('metrics.json',out/'metrics.json')
  (out/'runtime').write_text('%s %s %s %s'%(time.monotonic()-tic,g.i,g.t,g.co));os.chdir(home)
 return code

def publish(src):
 dest=root/src.parent.name
 assert not dest.exists() and int(sp.check_output(['df','-B1','--output=avail','/groups/kareem']).split()[-1])>=450000000000
 size=sum(int(sp.check_output(['du','-sb',str(x)]).split()[0]) for x in (root,src));assert size<496000000 and sum(len(list(x.rglob('*'))) for x in (root,src))<390
 shutil.copytree(src,dest);assert sha(src)==sha(dest)

if __name__=='__main__':
 home=P.cwd();root=P(sys.argv[1]);deadline=time.monotonic()+int(sys.argv[2]);assert __debug__ and int(os.environ['NSLOTS'])==16
 ranks=[P('processor0'),P('processor1')]
 h,path=P('source.sha256').read_text().split();assert digest(P(path))==h;shutil.copyfile(path,'restart_40.tar.gz');assert digest(P('restart_40.tar.gz'))==h
 manifest=base/'report/packages.sha256';assert digest(manifest)==digest(P('packages.sha256'));hashes={f:h for h,f in (s.split() for s in P('packages.sha256').read_text().splitlines())}
 import multiprocessing as mp
 good=0
 with ProcessPoolExecutor(8,mp_context=mp.get_context('fork')) as pool:
  fs={pool.submit(one,k):k for k in range(0,64,8)}
  for f in as_completed(fs):
   k=fs[f]
   try:
    code=f.result();publish(home/('a%02d'%k)/'report');print('returned',k,code,flush=True);good+=int(code==0)
   except Exception:traceback.print_exc()
 assert good==8
