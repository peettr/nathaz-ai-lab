import numpy as np,re
from judge import inject
from pathlib import Path as P

def arr(b,dt,k=1,off=0):
 m=re.search(rb'\n(\d+)\s*\(',b[off:]);j=off+m.end();a=np.frombuffer(b,dt,int(m[1])*k,j);j+=a.nbytes;assert b[j:j+1]==b')';return a,j+1

def add(f,du,dp):
 b=bytearray(f.read_bytes());k=du.shape[1];p=0
 for data in [du,dp]:
  if data is dp:p=b.index(b'procBoundary',p)
  m=re.search(rb'nonuniform\s+List<\w+>\s+(\d+)\s*\(',b[p:]);assert m and int(m[1])==len(data),(f,len(data));j=p+m.end();x=np.frombuffer(b,'<f8',len(data)*k,j).reshape(-1,k);x+=data;assert np.isfinite(x).all();p=j+x.nbytes;assert b[p:p+1]==b')'
 f.write_bytes(b)

def perturb(rank,t):
 d=rank/'constant/polyMesh';read=lambda n:(d/n).read_bytes()
 pts=arr(read('points'),'<f8',3)[0].reshape(-1,3);b=read('faces');a,j=arr(b,'<i4');assert (np.diff(a)==4).all();ix=arr(b,'<i4',1,j)[0].reshape(-1,4)
 o=arr(read('owner'),'<i4')[0];n=arr(read('neighbour'),'<i4')[0];nf=len(n);assert len(o)==len(ix)
 x,y,z=pts.T;psi=.5*np.exp(.5-2*((x+10)**2+(y-1)**2));dz=np.roll(z[ix],-1,axis=1)-z[ix];q=(psi[ix]*dz).sum(1)
 # oriented Stokes integral of psi dz, processor patch last
 bd=(d/'boundary').read_text();p=re.search(r'type\s+processor;[^}]*?nFaces\s+(\d+);[^}]*?startFace\s+(\d+);',bd);npf,start=map(int,p.groups());assert start+npf==len(q) and abs(q[nf:start]).max()<1e-12
 q[nf:start]=0.;res=np.bincount(o,q)-np.bincount(n,q[:nf],minlength=max(o)+1)
 centers=pts[ix].mean(1);sf=np.cross(pts[ix[:,2]]-pts[ix[:,0]],pts[ix[:,3]]-pts[ix[:,1]])*.5
 w=(sf*centers).sum(1)/3;vol=np.bincount(o,w)-np.bincount(n,w[:nf],minlength=len(res));assert vol.min()>0
 X=np.zeros((len(res),3));cnt=np.bincount(o)+np.bincount(n,minlength=len(res))
 # face pyramid volume centroid with origin as common apex
 for i in range(3):
  h=.75*w*centers[:,i];X[:,i]=(np.bincount(o,h)-np.bincount(n,h[:nf],minlength=len(res)))/vol
 assert (cnt==6).all();du=inject(X,np.zeros_like(X));dp=inject(centers[start:],np.zeros_like(centers[start:]))
 for ext in ('','_0'):
  add(rank/t/('U'+ext),du,dp);add(rank/t/('phi'+ext),q[:nf,None],q[start:,None])
 print(rank,'max_added_div',abs(res/vol).max(),'max_dU',np.linalg.norm(du,axis=1).max(),flush=True);assert abs(res/vol).max()<1e-9
 return X,q[start:]
