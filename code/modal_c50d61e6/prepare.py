import io,json,numpy as np
from pathlib import Path
from data100 import Dataset,checked,build,frame
from assemble_cb_frame import assemble
from linear import reduced
frames=('F008','F023','F073','F119')

def emit(stage,**kw):print(json.dumps(dict(stage=stage,**kw),allow_nan=False),flush=True)
def rms(x):return float(np.sqrt(np.mean(x.astype(float)**2)))
def groups(y,n):return y[:,:n],y[:,n:2*n],y[:,-1:]
def reference(ds,r):
    c=r['frame'];k=r['kind'];p=Path(r['path']);meta=json.loads(checked(p.with_name(c+'.json'),r['geometry_sha256']))
    G=build(frame(ds.G[c]),meta['section_scale']);d=meta['damper'];direct=np.subtract(G['xy'][d['j']],G['xy'][d['i']]).astype(float);direct/=np.linalg.norm(direct)
    weights={(node,j):sign*direct[j] for node,sign in [(d['i'],-1),(d['j'],1)] if node not in G['fixed'] for j in (0,1) if direct[j]}
    m=assemble(G,cutoff_hz=60.,physical=list(weights));b=np.array([weights.get(key,0.) for key in m['dofs']]);assert np.count_nonzero(b)==len(weights)
    nodes=[min(G['floors'][i],key=lambda z:z[1]['x_m'])[0] for i in sorted(G['floors'])];height=np.diff([0.]+[G['xy'][j][1] for j in nodes]);assert min(height)>0
    w=2*np.pi/np.array(meta['periods_s']);beta=.04/(w[0]+w[2]);load=np.load(io.BytesIO(checked(ds.root/p.name,r['cache_sha256'])),allow_pickle=False)
    from scipy.linalg import eigh
    lam=eigh(m['Kr'],m['Mr'],eigvals_only=True)[:16]
    assert len(lam)>0 and min(lam)>0
    r['zeta']=((beta*w[0]*w[2]+beta*lam)/(2*np.sqrt(lam))).tolist()
    r['natural_hz']=(np.sqrt(lam)/(2*np.pi)).tolist()
    u,s=reduced(k,G,m,nodes,beta*w[0]*w[2],beta,load,b,d['K'],d['c']*.05**(d['alpha']-1))
    return np.column_stack([u,np.diff(u,axis=1,prepend=0)/height,s])

def metrics(pred,ref,r):
    peak=np.array(r['peak_native']);err=abs(abs(pred).max(0)/peak-1)
    def rel(a,b):return float(np.linalg.norm(a-b)/np.linalg.norm(b))
    return dict(residual_pred=pred[-200:].mean(0).tolist(),residual_ref=ref[-200:].mean(0).tolist(),frame=r['frame'],rel=rel(pred,ref),peak=float(np.median(err)),peak_by_floor=err.tolist(),centered=rel(pred-pred.mean(0),ref-ref.mean(0)) if r['kind']=='WIND' else None)

def prepare(folder,sha):
    ds=Dataset(folder,sha);assert set(ds.rows)=={(c,k,0) for c in frames for k in ('EQ',)}
    constants=json.loads(Path(__file__).with_name('constants.json').read_text())['physical']
    data={};switch=False
    for c,k,i in sorted(ds.rows):
        g,x,y,sc,r=ds.read(c,k,i);x=x*np.float32((9.80665 if k=='EQ' else 1e5)/constants[k]);n=len(g);a=groups(y,n);v=list(map(rms,a));switch|=v[1]<.1
        emit('step0',frame=c,kind=k,rms=v,absmax=[float(abs(t).max()) for t in a],input_rms=rms(x),input_physical_rms=rms(x)*constants[k])
        data[c,k]=g,x,y*sc,sc,r
    assert not switch
    emit('scale_policy',use_b0=switch)
    for (c,k),(g,x,y,sc,r) in data.items():
        n=len(g);z=reference(ds,r);assert z.shape==y.shape and np.isfinite(z).all();u,a,s=map(rms,groups(z,n));assert min(u,a,s)>0
        if switch:sc=np.array([u]*n+[a]*n+[s],dtype='f')
        emit('B0',kind=k,b0_scale=[u,a,s],used_scale=[float(sc[j]) for j in (0,n,-1)],**metrics(z[:,n:2*n],y[:,n:2*n],r))
        data[c,k]=g,x,y/sc,sc,r
    return data
