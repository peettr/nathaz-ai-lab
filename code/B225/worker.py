import readers
A=False
end=121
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
   x=get(t,'vorticity',3)[idx,2];return x
  except (OSError,AssertionError,ValueError):time.sleep(.1)
 raise ValueError(t)

def one(k):
 wd=home/('a%02d'%k);wd.mkdir();os.chdir(wd);g=Guard();rc=99;tic=time.monotonic();data=[]
 try:
  with open('setup.log','w') as f:
   import contextlib
   with contextlib.redirect_stdout(f):B,idx=prepare(k)
  if A:
   readers.test();ref=base/'report/roi.npz';assert digest(ref)=='20bb8062118e0d7888aa5b1b65b9a57d60a702bc2192e85b980da56ae1fe76e2'
   shutil.copyfile(ref,'ref.npz');assert digest(P('ref.npz'))==digest(ref)
   with np.load('ref.npz') as z:
    V=z['V'];wt=np.sqrt(V);assert np.array_equal(z['index'],idx);M=np.linalg.svd(z['W']*wt,full_matrices=False)[2][:10]*wt
    assert np.allclose(abs(M[1:3]),abs(B));M[1:3]=B
   sp.run(['mpirun','-launcher','fork','-np','2','postProcess','-parallel','-func','vorticity','-time','100'],check=True,stdout=open('initial.log','w'))
   x=observe('100',B,idx);W=[x.astype(np.float32)];C=[M@x]
  cmd=['timeout','-k','15',str(max(1,int(deadline-time.monotonic()))),'mpirun','-launcher','fork','-np','2','pimpleFoam','-parallel']
  proc=sp.Popen(cmd,stdout=sp.PIPE,stderr=sp.STDOUT,universal_newlines=True,start_new_session=True)
  try:
   with open('pimpleFoam.log','w') as log:
    for line in proc.stdout:
     log.write(line);t=g.feed(line)
     if t is None:continue
     if g.i%100==0:
      assert int(sp.check_output(['du','-sb',str(home)]).split()[0])<4800000000
      if True:print('Time =',t-100,flush=True)
     j=round((t-100)*10)
     if (1<=j<=300 if A else j==51 or 140<=j<=210) and abs(t-100-j/10)<1e-7:
      name=format(t,".12g")
      x=observe(name,B,idx)
      if A:W.append(x.astype(np.float32));C.append(M@x)
      if j==51 or 140<=j<=210:data.append([j/10,*(B@x)])
   rc=proc.wait(timeout=35)
  finally:
   if proc.poll() is None:
    os.killpg(proc.pid,signal.SIGTERM)
    try:proc.wait(timeout=15)
    except sp.TimeoutExpired:os.killpg(proc.pid,signal.SIGKILL);proc.wait()
  if rc==0:
   a=np.array(rows(P('postProcessing/forces/100/forces.dat')));assert len(a)==g.i+1 and a[0,0]==100 and a[-1,0]==end and g.co<=.8
   assert [round(x[0]*10) for x in data]==[51]+list(range(140,211))
   d=np.array(data);r=judge.response(d[:,0],np.linalg.norm(d[:,1:],axis=1));cl=20*(a[:,2]+a[:,5]);peaks=[judge.peak(a[:,0]-100,cl,.323580,T,1) for T in (3/.16425,21)]
   P('metrics.json').write_text(json.dumps(dict(index=k,R=r,dCl=peaks,Co=g.co,steps=g.i),allow_nan=False))
 except Exception:P('error.log').write_text(traceback.format_exc());rc=91
 finally:
  out=P('report');code=collect(out,rc,end);np.savetxt(out/'pod.csv',data,delimiter=',',header='tau,a2,a3')
  if code==0 and A:
   try:
    W=np.array(W);C=np.array(C);assert W.shape==(301,len(V)) and C.shape==(301,10)
    np.savez(out/'roi.npz',W=W,C=C,V=V,index=idx,M=M,tau=np.arange(301)/10)
    readers.analyze(W,C,V,out)
   except Exception:traceback.print_exc();code=92
  if P('metrics.json').exists():shutil.copyfile('metrics.json',out/'metrics.json')
  (out/'runtime').write_text('%s %s %s %s'%(time.monotonic()-tic,g.i,g.t,g.co));os.chdir(home)
 return code

def publish(src):
 dest=root/src.parent.name
 assert not dest.exists() and int(sp.check_output(['df','-B1','--output=avail','/groups/kareem']).split()[-1])>=450000000000
 def gate():assert int(sp.check_output(['df','-B1','--output=avail','/groups/kareem']).split()[-1])>=450000000000
 def fits(files):return int(sp.check_output(['du','-sb',str(root)]).split()[0])+sum(f.stat().st_size for f in files)<98000000 and len(list(root.rglob('*')))+len(files)+8<=100
 files=[f for f in src.rglob('*') if f.is_file()];ok=fits(files)
 if not ok:files=[f for f in files if 'forces' in f.parts or f.name=='status' or f.name.endswith('.log.gz')]
 assert fits(files);gate();dest.mkdir()
 for f in sorted(files,key=lambda f:f.name=='roi.npz'):
  target=dest/f.relative_to(src);gate();target.parent.mkdir(parents=True,exist_ok=True);tmp=target.with_name(target.name+'.part');gate()
  with f.open('rb') as inp,tmp.open('xb') as out:shutil.copyfileobj(inp,out)
  assert tmp.stat().st_size==f.stat().st_size and digest(tmp)==digest(f) and not target.exists();gate();tmp.rename(target)
 assert ok and sha(src)==sha(dest)

if __name__=='__main__':
 home=P.cwd();root=P(sys.argv[1]);deadline=time.monotonic()+int(sys.argv[2]);assert __debug__ and int(os.environ['NSLOTS'])==2
 ranks=[P('processor0'),P('processor1')]
 h,path=P('source.sha256').read_text().split();assert digest(P(path))==h;shutil.copyfile(path,'restart_40.tar.gz');assert digest(P('restart_40.tar.gz'))==h
 manifest=base/'report/packages.sha256';assert digest(manifest)==digest(P('packages.sha256'));hashes={f:h for h,f in (s.split() for s in P('packages.sha256').read_text().splitlines())}
 k=40;code=one(k);publish(home/("a%02d"%k)/"report");print("returned",k,code);sys.exit(code)
