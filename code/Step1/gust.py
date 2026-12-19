import numpy as np
pi=np.pi
def phases(T,origin):
 assert T>0
 return np.column_stack((np.arange(64),origin+T*np.arange(64)/64,2*pi*np.arange(64)/64))
def inject(X,U):
 x,y=X[:,0]+10,X[:,1]-1
 return U+np.column_stack((-y,x,x*0))*2*np.exp(.5-2*(x*x+y*y))[:,None]
def pod(X,V,W):
 i=(X[:,0]>.5)&(X[:,0]<4)&(abs(X[:,1])<2);assert np.all(V[i]>0)
 wt=np.sqrt(V[i]);_,s,B=np.linalg.svd(W[:,i]*wt,full_matrices=False);assert s[2]>0
 return lambda v:np.linalg.norm((v[:,i]*wt)@B[1:3].T,axis=1)
def window(t,y,a,b):
 assert np.all(np.diff(t)>0) and t[0]<=a<b<=t[-1] and np.isfinite(y).all()
 return np.r_[np.interp(a,t,y),y[(t>a)&(t<b)],np.interp(b,t,y)]
def response(t,r):
 base=np.interp(5.1,t,r);assert t[0]<=5.1 and base>0
 d=window(t,r,14,21)/base-1;return d[np.argmax(abs(d))]
def peak(t,cl,amp,T,N):return abs(window(t,cl,0,N*T)).max()-amp
def A(d):
 assert np.isfinite(d).all() and abs(d.mean())>1e-12
 return np.ptp(d)/d.mean()
def stats(d,dt,grid):
 assert len(d)==64 and len(dt)==len(grid)==8
 a,b=A(d),A(d[::8]);assert a and b
 return a,max(abs(A(v)/b-1) for v in (dt,grid)),abs(A(d[::2])/a-1)
if __name__=='__main__':
 k,t,p=phases(6,0).T;X=np.array([[1.,0],[2,0],[3,0],[5,0]])
 W=np.column_stack((3+0*p,np.sin(p),np.cos(p),100*p));proj=pod(X,np.ones(4),W)
 tau=np.array([0,5.1,14,17,18,21,22]);R=[];D=[]
 for x in p:
  f=np.array([1,1,1,1-.01-.17*np.sin(x),1,1,4]);R.append(response(tau,proj(np.column_stack((3+0*f,f*np.sin(x),f*np.cos(x),f*100)))))
  D.append(peak(tau,np.array([0,0,0,-.42-.01*np.cos(x),0,0,2]),.32,6,3))
 d=np.array(D);assert np.allclose(R,-.01-.17*np.sin(p)) and np.allclose(stats(d,d[::8],d[::8]),[.2,0,0]);assert np.allclose(inject(np.array([[-9.5,1,0]]),np.zeros((1,3))),[[0,1,0]])
 print('synthetic only',len(R),np.argmin(R),min(R),np.argmax(R),max(R),stats(d,d[::8],d[::8]))
