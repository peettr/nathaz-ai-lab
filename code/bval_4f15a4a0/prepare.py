import io,json,numpy as np
from pathlib import Path
from data100 import Dataset,checked,build,frame
from assemble_cb_frame import assemble
from linear import reduced
frames=('F008','F023','F073','F119')

def emit(stage,**kw):print(json.dumps(dict(stage=stage,**kw),allow_nan=False),flush=True)
def rms(x):return float(np.sqrt(np.mean(x.astype(float)**2)))
def groups(y,n):return y[:,:n],y[:,n:2*n],y[:,-1:]
def reference(ds,r,load,geom):
    c=r['frame'];k=r['kind'];p=Path(r['path']);meta=json.loads(checked(p.with_name(c+'.json'),r['geometry_sha256']))
    G=build(frame(geom[c]),meta['section_scale']);d=meta['damper'];direct=np.subtract(G['xy'][d['j']],G['xy'][d['i']]).astype(float);direct/=np.linalg.norm(direct)
    weights={(node,j):sign*direct[j] for node,sign in [(d['i'],-1),(d['j'],1)] if node not in G['fixed'] for j in (0,1) if direct[j]}
    m=assemble(G,cutoff_hz=60.,physical=list(weights));b=np.array([weights.get(key,0.) for key in m['dofs']]);assert np.count_nonzero(b)==len(weights)
    nodes=[min(G['floors'][i],key=lambda z:z[1]['x_m'])[0] for i in sorted(G['floors'])];height=np.diff([0.]+[G['xy'][j][1] for j in nodes]);assert min(height)>0
    w=2*np.pi/np.array(meta['periods_s']);beta=.04/(w[0]+w[2])
    from scipy.linalg import eigh
    lam=eigh(m['Kr'],m['Mr'],eigvals_only=True)[:5]
    assert len(lam)==5 and min(lam)>0
    r['natural_hz']=(np.sqrt(lam)/(2*np.pi)).tolist()
    C=d['c'];alpha=d['alpha'];coef=C*.05**(alpha-1)
    assert C>0 and 0<alpha<=1 and d['K']>0
    def solve(co):
        u,v=reduced(k,G,m,nodes,beta*w[0]*w[2],beta,load,b,d['K'],co)
        return np.diff(u,axis=1,prepend=0)/height,v
    initial,v=solve(coef);trace=[coef]
    for it in range(1,21):
        den=float([邮箱]*(v[0]**2+v[-1]**2))
        power=abs(v)**(1+alpha);num=float(power.sum()-.5*(power[0]+power[-1]))
        assert den>0 and num>0 and np.isfinite([den,num]).all()
        new=C*num/den;change=abs(new/coef-1)
        assert np.isfinite(new) and new>0 and abs(new*den-C*num)<=1e-10*C*num
        trace.append(new);coef=new;pred,v=solve(coef)
        assert np.isfinite(pred).all() and np.isfinite(v).all()
        if change<=.01:break
    return initial,pred,dict(iterations=it,converged=bool(change<=.01),change=change,coefficients=trace)

def metrics(pred,ref,r):
    peak=np.array(r['peak_native']);err=abs(abs(pred).max(0)/peak-1)
    def rel(a,b):return float(np.linalg.norm(a-b)/np.linalg.norm(b))
    return dict(frame=r['frame'],rel=rel(pred,ref),peak=float(np.median(err)),peak_by_floor=err.tolist(),centered=rel(pred-pred.mean(0),ref-ref.mean(0)) if r['kind']=='WIND' else None)

