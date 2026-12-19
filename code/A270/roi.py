from pathlib import Path as P
import numpy as np,re,subprocess as sp,sys

def field(f,k):
 b=f.read_bytes();m=re.search(rb'internalField\s+nonuniform\s+List<\w+>\s+(\d+)\s*\(',b);assert m,f
 n=int(m[1]);j=m.end();assert b[j+n*k*8:j+n*k*8+1]==b')',f
 a=np.frombuffer(b,'<f8',n*k,j).reshape(n,k);assert np.isfinite(a).all();return a

def get(t,f,k):return np.vstack([field(P('processor%d'%r)/t/f,k) for r in (0,1)])
def run(names):
 assert len(names)==64
 for what,when in [('writeCellCentres','160'),('writeCellVolumes','160'),('vorticity','160:')]:
  sp.run(['mpirun','-np','2','postProcess','-parallel','-func',what,'-time',when],check=True)
 X=get('160','C',3);V=get('160','V',1)[:,0];assert len(X)==len(V)==141600 and min(V)>0
 m=(X[:,0]>.5)&(X[:,0]<4)&(abs(X[:,1])<2);assert m.sum()>100
 W=np.stack([get(t,'vorticity',3)[m,2] for t in names]);U=np.stack([get(t,'U',3)[m,0] for t in names]);w=np.sqrt(V[m]);_,s,B=np.linalg.svd(W*w,full_matrices=False);assert s[2]>0
 np.savez_compressed('roi.npz',time=np.array(names,float),X=X[m],V=V[m],index=np.where(m)[0],ux=U,W=W,s=s,modes=B[1:3],coeff=(W*w)@B[1:3].T)
 print(W.shape,s[:5])
if __name__=='__main__':run(sys.argv[1:])
