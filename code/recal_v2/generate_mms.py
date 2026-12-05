#!/usr/bin/env python3
"""Analytic continuum fields and RHS, not discrete residuals. Run on CRC."""
import functools
import numpy as np
import sympy as sp

NU=1.5e-5
NX=(64,128,256,512)
NZ=(16,32,64,128)

def psi_expr(x,z):
    T=1+sp.tanh((x-1)/sp.Rational('0.30'))
    E=sp.exp(-z/(sp.Rational('0.15')+sp.Rational('0.08')*x))
    return 2*z+sp.Rational('0.8')*z*z-sp.Rational('0.80')*T*z*(1-z)*E

@functools.lru_cache(None)
def primitive():
    x,z=sp.symbols('x z', real=True)
    T=1+sp.tanh((x-1)/sp.Rational('0.30'))
    E=sp.exp(-z/(sp.Rational('0.15')+sp.Rational('0.08')*x))
    psi=psi_expr(x,z)
    fs=[sp.diff(psi,z),-sp.diff(psi,x),.025+.045*(1-sp.exp(-2.5*z))+.016*T*E+.10*z*z,2+5*z+.65*T*E+10*z*z]
    diff=lambda f:[f, f.diff(x), f.diff(z), f.diff(x,2), f.diff(x,z), f.diff(z,2)]
    return sp.lambdify((x,z), [diff(f) for f in fs], 'numpy', cse=True)

class J:
    """First spatial derivative jet; coefficients differentiated on active OF10 branches."""
    def __init__(self,v,x=0.,z=0.): self.v,self.x,self.z=v,x,z
    @staticmethod
    def asj(s): return s if isinstance(s,J) else J(s)
    def __add__(a,b):
        b=J.asj(b); return J(a.v+b.v,a.x+b.x,a.z+b.z)
    __radd__=__add__
    def __neg__(a): return J(-a.v,-a.x,-a.z)
    def __sub__(a,b): return a+-J.asj(b)
    def __rsub__(a,b): return J.asj(b)+-a
    def __mul__(a,b):
        b=J.asj(b); return J(a.v*b.v,a.x*b.v+a.v*b.x,a.z*b.v+a.v*b.z)
    __rmul__=__mul__
    def __pow__(a,p):
        d=p*np.power(a.v,p-1); return J(np.power(a.v,p),d*a.x,d*a.z)
    def __truediv__(a,b): return a*J.asj(b)**-1.
    def __rtruediv__(a,b): return J.asj(b)*a**-1.
    def tanh(a):
        v=np.tanh(a.v); return J(v,(1-v*v)*a.x,(1-v*v)*a.z)
    def choose(a,b,c):
        b=J.asj(b); return J(*(np.where(c,t,s) for t,s in zip((a.v,a.x,a.z),(b.v,b.x,b.z))))
    def mn(a,b): return a.choose(b,a.v<=J.asj(b).v)
    def mx(a,b): return a.choose(b,a.v>=J.asj(b).v)

def evaluate(x,z,variant='ref'):
    (u,w,k,o)=primitive()(x,z)
    U,W,K,O=(J(*f[:3]) for f in (u,w,k,o))
    ux,wx,kx,ox=(J(f[1],f[3],f[4]) for f in (u,w,k,o))
    uz,wz,kz,oz=(J(f[2],f[4],f[5]) for f in (u,w,k,o))
    d=J(np.maximum(z,1e-12),0.,np.asarray(z)>0)
    beta_star,a1,b1,c1=.09,.31,1.,10.
    cd=2*.856*(kx*ox+kz*oz)/O
    a=K**.5/(beta_star*O*d); b=500*NU/(d*d*O)
    f1=a.mx(b).mn(4*.856*K/(cd.mx(1e-10)*d*d)).mn(10.)**4
    f1=f1.tanh(); f2=((2*a).mx(b).mn(100.)**2).tanh()
    s2=2*ux**2+2*wz**2+(uz+wx)**2
    M=(a1*O).mx(b1*f2*(s2.mx(1e-30)**.5))
    nut=a1*K/M
    blend=lambda A,B: B+(A-B)*f1
    Dk=NU+nut*blend(.85,1.0); Do=NU+nut*blend(.5,.856)
    gamma=blend(5/9,.44); beta=blend(.075,.0828)
    pk=(nut*s2).mn(c1*beta_star*K*O)
    po=gamma*s2.mn((c1/a1)*beta_star*O*M)
    diff=lambda D,f: D.v*(f[3]+f[5])+D.x*f[1]+D.z*f[2]
    vertical=0. if variant=='wzero' else W.v
    adv=lambda f: U.v*f[1]+vertical*f[2]
    viscosity=NU+nut.v
    sx=adv(u)-viscosity*(u[3]+u[5])-2*nut.x*u[1]-nut.z*(u[2]+w[1])
    sz=adv(w)-viscosity*(w[3]+w[5])-nut.x*(u[2]+w[1])-2*nut.z*w[2]
    sk=adv(k)-diff(Dk,k)-pk.v+beta_star*K.v*O.v
    so=adv(o)-diff(Do,o)-po.v+beta.v*O.v**2
    if variant!='no_cd': so=so-(1-f1.v)*cd.v
    if variant=='wzero': sz=np.zeros_like(sz)
    return {'U':U.v,'W':W.v,'k':K.v,'omega':O.v,'nut':nut.v,
            'Su':sx,'Sw':sz,'Sk':sk,'Somega':so,'CD':cd.v,'F1':f1.v,'div':ux.v+wz.v}

if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser(); p.add_argument('output'); p.add_argument('--n',type=int,default=16)
    p.add_argument('--variant',choices=['ref','no_cd','wzero'],default='ref'); a=p.parse_args()
    x,z=np.meshgrid((np.arange(4*a.n)+.5)/a.n,(np.arange(a.n)+.5)/a.n)
    f=evaluate(x,z,a.variant)
    if not all(np.all(np.isfinite(v)) for v in f.values()) or np.max(np.abs(f['div']))>1e-12:
        raise RuntimeError('non-finite or non-solenoidal analytic fields')
    np.savez_compressed(a.output,x=x,z=z,**f)
