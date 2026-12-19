import numpy as np
F=.16425
# Nonblind: exact DMD, volume metric, fit all snapshots with time origin at requested time

def dmd(W,V,t,target,rank=10):
    dt=np.diff(t);assert np.allclose(dt,.1) and len(t)==62
    w=np.sqrt(V); Z=W*w; X=Z[:-1].T; Y=Z[1:].T
    U,s,Q=np.linalg.svd(X,full_matrices=False);r=min(rank,int(sum(s>s[0]*1e-7)));assert r>=2
    H=Y@(Q[:r].T/s[:r]); L,E=np.linalg.eig(U[:,:r].T@H); modes=H@E
    freq=np.angle(L)/(.2*np.pi); ok=np.flatnonzero((freq>0)&(abs(L)>1e-9));assert len(ok)
    j=ok[np.argmin(abs(freq[ok]-F))]; D=L[:,None]**np.arange(len(t))
    G=(modes.conj().T@modes)*(D.conj()@D.T);rhs=np.sum((modes.conj()[邮箱])*D.conj(),axis=1)
    b=np.linalg.lstsq(G,rhs,rcond=1e-12)[0]; error=np.linalg.norm(Z.T-modes@(D*b[:,None]))/np.linalg.norm(Z)
    amp=2*np.average(abs(modes[:,j]*b[j])/w,weights=V)*abs(L[j])**((target-t[0])*10)
    out=[amp,freq[j],error,r];assert np.isfinite(out).all();return out

def test():
    t=np.arange(62)*.1;x=np.arange(17)*2*np.pi/17;V=1+.2*np.cos(x)
    for f,a in [(.16425,1.),(.15,.82),(.16425,1.16)]:
        W=3+a*np.cos(x+2*np.pi*f*t[:,None])+.3*np.sin(2*x+4*np.pi*f*t[:,None]);out=dmd(W.astype('f'),V,t,3.1);print('synthetic',out,flush=True);assert abs(out[0]-a)<1e-5 and abs(out[1]-f)<1e-5

def analyze(W,C,V,out):
    z=C[:,1]+1j*C[:,2];sgn=np.sign(np.imag(np.vdot(z[:50],z[1:51])));assert sgn!=0
    rows=[]
    for j in range(51,301):
        k=min(j-30,239);t=np.arange(k,k+62)/10;Z=z[k:k+62];q=Z*np.exp(-2j*np.pi*sgn*F*t)
        dem=abs((q[1:-1].sum()+.5*(q[0]+q[-1]))/61)
        rows.append([j/10,abs(z[j]),dem,*dmd(W[k:k+62],V,t,j/10)])
    np.savetxt(out/'nonblind.csv',rows,delimiter=',',header='tau,frozen,demod,dmd,f1,rel_fit_error,rank')
if __name__=='__main__':test()
