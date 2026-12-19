"""Read-only CRC screen. Frozen scalar defect responses, not OpenFOAM results."""
import argparse
import importlib.util
import itertools
import json
import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.linalg import spsolve


def grid(n, faces=False):
    d=0 if faces else .5
    return np.meshgrid((np.arange(4*n+int(faces))+d)/n,(np.arange(n+int(faces))+d)/n)


def fields(m, x,z,p):
    a,b,h,loc,om,kamp=p
    u,w,ka,oa=m.primitive()(x,z)
    J=m.J
    k,o=J(*ka[:3]),J(*oa[:3])
    # Modulate both fields by a smooth aligned layer, without changing velocity.
    t=((J(z,0,1)-loc-a*J(x,1,0))/h).tanh()
    k=k*(1+kamp*t); o=om*o*(1+b*t)
    dist=J(np.maximum(z,1e-12),0,np.asarray(z)>0)
    cd=1.712*(k.x*o.x+k.z*o.z)/o.v
    F=np.tanh(np.minimum(np.minimum(np.maximum(np.sqrt(k.v)/(.09*o.v*dist.v),500*m.NU/(dist.v**2*o.v)),3.424*k.v/(np.maximum(cd,1e-10)*dist.v**2)),10)**4)
    S2=2*u[1]**2+2*w[2]**2+(u[2]+w[1])**2
    beta=.0828-.0078*F
    gamma=.44+(5/9-.44)*F
    prod=np.minimum(S2/o.v,.9*o.v)
    cross=(1-F)*cd
    # Frozen production, coefficients and gradient; signed local terms, not full Jacobian.
    rk=.09*o.v-prod
    ro=beta*o.v-cross/o.v
    nut=k.v/o.v
    D=m.NU+nut*(.856-.356*F)
    po=gamma*np.minimum(S2,.9*o.v**2)
    return k.v,o.v,rk,ro,prod/(.09*o.v),cross,D,o.x,o.z,u[0],w[0],po,beta


def response(m,n,p):
    x,z=grid(n); xf,zf=grid(n,True)
    k,o,rk,ro,ratio,cd,D,*_=fields(m,x,z,p)
    import sympy as sp
    a,b=sp.symbols('x z'); psi=sp.lambdify((a,b),m.psi_expr(a,b),'numpy')(xf,zf)
    # Per-unit-depth fluxes are streamfunction increments, exactly conservative.
    fx=np.diff(psi,axis=0); fz=-np.diff(psi,axis=1)
    ix=np.arange(x.size).reshape(x.shape); diag=ro.copy().ravel()/n**2
    rr=[]; cc=[]; vv=[]
    def face(i,j,f,g):
        i,j,f,g=(q.ravel() for q in (i,j,f,g))
        np.add.at(diag,i,g+.5*f); np.add.at(diag,j,g-.5*f)
        rr.extend((i,j)); cc.extend((j,i)); vv.extend((.5*f-g,-.5*f-g))
    face(ix[:,:-1],ix[:,1:],fx[:,1:-1],.5*(D[:,:-1]+D[:,1:]))
    face(ix[:-1,:],ix[1:,:],fz[1:-1,:],.5*(D[:-1,:]+D[1:,:]))
    for ids,ds in ((ix[:,0],D[:,0]),(ix[:,-1],D[:,-1]),(ix[0,:],D[0,:]),(ix[-1,:],D[-1,:])):
        np.add.at(diag,ids,2*ds)
    rr.append(ix.ravel()); cc.append(ix.ravel()); vv.append(diag)
    mat=coo_matrix((np.concatenate(vv),(np.concatenate(rr),np.concatenate(cc))),shape=(x.size,x.size)).tocsc()
    rhs=-cd.ravel()/n**2
    y=spsolve(mat,rhs)
    if not np.all(np.isfinite(y)): raise RuntimeError('nonfinite response')
    return dict(n=n, e_omega=float(np.linalg.norm(y)/np.linalg.norm(o)), relative_linear_residual=float(np.linalg.norm(mat@y-rhs)/max(np.linalg.norm(rhs),1e-300)))


def main():
    p=argparse.ArgumentParser(); p.add_argument('generator'); a=p.parse_args()
    spec=importlib.util.spec_from_file_location('v4_mms',a.generator); m=importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    x,z=grid(24); base=m.primitive()(x,z); u,w=base[:2]
    rms=lambda y: float(np.sqrt(np.mean(y*y)))
    # U equation of (I) is unchanged by k/omega changes.
    w_u=rms(w[0]*u[2])/rms(u[0]*u[1]+w[0]*u[2]-.1*(u[3]+u[5]))
    passing=[]; extrema=[]
    for q in itertools.product((-.20,0,.20),(.10,.22,.38),(.04,.09,.16),(.16,.34,.56),(.75,1.,1.5,2.,3.,5.),(.10,.35,.6)):
        k,o,rk,ro,r,cd,D,*_=fields(m,x,z,q)
        extrema.append((float(r.max()),float(ro.min())))
        if w_u<.10 or min(rk.min(),ro.min(),k.min(),o.min())<=0: continue
        passing.append((rms(cd)/rms(o),q))
    xf,zf=np.meshgrid(np.linspace(0,4,257),np.linspace(0,1,65)); out=[]
    for _,q in sorted(passing,reverse=True)[:24]:
        k,o,rk,ro,r,cd,D,*_=fields(m,xf,zf,q)
        if min(rk.min(),ro.min(),k.min(),o.min())<=0: continue
        xx,zz=grid(64)
        _,oo,_,_,_,cd0,dd,ox,oz,uu,ww,po,beta=fields(m,xx,zz,q)
        diff=(np.gradient(dd*ox,1/64,axis=1,edge_order=2)+np.gradient(dd*oz,1/64,axis=0,edge_order=2))
        source=uu*ox+ww*oz-diff-po+beta*oo**2-cd0
        estimates=[response(m,n,q) for n in (24,48)]
        out.append(dict(params=q, k_min=float(k.min()),omega_min=float(o.min()),rk_min=float(rk.min()),ro_min=float(ro.min()),P_eps_max=float(r.max()),CD_rms=rms(cd),CD_source_fraction_fd=rms(cd0)/rms(source),response=estimates))
    out.sort(key=lambda a:min(r['e_omega'] for r in a['response']),reverse=True)
    print(json.dumps(dict(W_U_fraction=w_u,tested=len(extrema),passed_coarse=len(passing),evaluated=out,parameter_order=['slope','omega_amplitude','width','height','omega_scale','k_amplitude'],warning='Scalar frozen omega estimate only; requires independent full source and CD-fraction verification before release'),allow_nan=False))

if __name__=='__main__': main()
