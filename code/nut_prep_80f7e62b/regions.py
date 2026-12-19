import numpy as np

def quant(a,w,q):
    i=np.argsort(a); s=np.cumsum(w[i],dtype=np.float64)
    return a[i[np.searchsorted(s,q*s[-1],side='left')]]

def regions(C,V,nut,nu,delta=None):
    assert nu>0 and np.isfinite(nu) and C.shape==(len(V),3) and nut.shape==V.shape==(len(V),)
    assert (V>0).all() and all(np.isfinite(a).all() for a in (C,V,nut))
    if delta is not None: assert delta.shape==V.shape and np.isfinite(delta).all()
    x,y=C[:,0],abs(C[:,1]); r=nut/nu
    assert np.isfinite(r).all()
    for name,l,h,b,t in [('shear',0,2,.4,1.2),('near',.5,3,0,1),('far',3,7,0,1.5)]:
        m=(x>=l)&(x<=h)&(y>=b)&(y<=t)
        assert m.any(),name
        a,w=r[m],V[m]
        yield dict(region=name,cells=len(a),volume=w.sum(),nu=nu,median=quant(a,w,.5),mean=np.average(a,weights=w),p90=quant(a,w,.9),delta_median='' if delta is None else quant(delta[m],w,.5),nonpositive=int((a<=0).sum()))

def mid(C,r):
    from scipy.spatial import cKDTree
    z=C[:,2]; lo=z[z<2-1e-7].max(); hi=z[z>2+1e-7].min()
    assert not (abs(z-2)<1e-7).any()
    i=np.where(abs(z-lo)<1e-7)[0]; j=np.where(abs(z-hi)<1e-7)[0]
    d,k=cKDTree(C[j,:2]).query(C[i,:2]); assert d.max()<1e-7 and len(i)==len(j)==len(np.unique(k))
    return C[i,:2],((hi-2)*r[i]+(2-lo)*r[j[k]])/(hi-lo)
