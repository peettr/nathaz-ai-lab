"""Figure 3 registration; refs = four calibrated ux fields in ROI cell order, NaN masks permitted."""
import numpy as np

def align(ux,V,refs,coeff):
    ux,V,refs,coeff=map(np.asarray,(ux,V,refs,coeff))
    assert ux.shape==(64,len(V)) and refs.shape==(4,len(V)) and coeff.shape==(64,2)
    assert np.isfinite(ux).all() and np.isfinite(coeff).all() and (V>0).all()
    k=np.arange(64); scores=[]
    for j,ref in enumerate(refs):
        mask=np.isfinite(ref); assert mask.sum()>=8
        scores.append(np.average((ux[(k+j*16)%64][:,mask]-ref[mask])**2,weights=V[mask],axis=1))
    def ties(x): return np.flatnonzero(np.isclose(x,x.min(),atol=1e-13,rtol=1e-9))
    joint=ties(np.mean(scores,axis=0)); single=[ties(x) for x in scores]
    worst=max(abs((int(i)-int(j)+32)%64-32) for i in joint for s in single for j in s)
    zero=int(joint[0]); ids=(zero+k)%64
    z=coeff[ids,0]+1j*coeff[ids,1]; assert np.all(abs(z)>0)
    turn=np.angle(np.roll(z,-1)/z); direction=int(np.sign(turn.sum()))
    angle=np.mod(direction*np.angle(z/z[0]),2*np.pi)
    pod_ok=bool(np.all(direction*turn>0) and np.isclose(abs(turn.sum()),2*np.pi) and np.all(abs(np.angle(np.exp(1j*(angle[::16]-np.arange(4)*np.pi/2))))<np.pi/4))
    return dict(zero=zero,joint=joint.tolist(),individual=[a.tolist() for a in single],error_rad=min(np.pi,(worst+.5)*np.pi/32) if pod_ok else np.pi,pod_ok=pod_ok,direction=direction,angles=angle[::16].tolist(),indices=ids[::8].tolist(),mse=np.asarray(scores).tolist())

if __name__=='__main__':
    a=np.arange(64)*np.pi/32; v=np.ones(12); u=np.cos(a[:,None]+np.arange(12)); c=np.c_[np.cos(a),-np.sin(a)]
    f=u[[63,15,31,47]].copy(); x=align(u,v,f,c)
    assert x['zero']==63 and x['direction']==-1 and x['error_rad']==np.pi/64
    f[0]=u[1]; y=align(u,v,f,c); assert y['individual'][0]==[1] and y['error_rad']<np.pi/8
    d=align(u*0,v,f,c); assert d['error_rad']==np.pi and len(d['joint'])==64
    assert align(u,v,f,c* [1,0]+[0,1])['error_rad']==np.pi
    print('synthetic only PASS wrap, mirrored POD axes, inconsistent panels, ambiguity, invalid orbit',x['indices'],x['error_rad'])
