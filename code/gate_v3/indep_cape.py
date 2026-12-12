"""CAPE without MetPy. Pseudoadiabat RK4, Tv correction, fine lnp integration."""
import numpy as np
RD,CP,EPS,LV=287.05,1005.0,0.622,2.501e6
KAP=RD/CP
def es(T): return 611.2*np.exp(17.67*(T-273.15)/(T-29.65))
def rs(p,T): e=es(T); return EPS*e/(p-e)
def tv(T,r): return T*(1+r/EPS)/(1+r)
def lcl(p,T,r):
    lo,hi=np.log(1000.),np.log(p)   # Pa
    f=lambda lp:(lambda P:rs(P,T*(P/p)**KAP)-r)(np.exp(lp))
    if f(hi)<=0: return p,T
    for _ in range(80):
        m=.5*(lo+hi)
        if f(m)>0: lo,hi=lo,m
        else: lo,hi=m,hi
    P=np.exp(.5*(lo+hi)); return P,T*(P/p)**KAP
def dTdlnp(lp,T):
    r=rs(np.exp(lp),T)
    return (RD*T+LV*r)/(CP+LV*LV*r*EPS/(RD*T*T))
def integrate(p,T,r,pT,pr,p0,dlp=5e-4,coarse=False):
    """p,T,r env (Pa,K,kg/kg); parcel starts p0 with T pT, mixing ratio pr."""
    pl,Tl=lcl(p0,pT,pr)
    top=p[-1]
    if pl<=top: return 0.,pl,Tl
    n=int(np.ceil((np.log(pl)-np.log(top))/dlp)); g=np.linspace(np.log(pl),np.log(top),n+1)
    P=np.empty(n+1);P[0]=Tl
    for i in range(n):
        h=g[i+1]-g[i];t=P[i]
        k1=dTdlnp(g[i],t);k2=dTdlnp(g[i]+h/2,t+h*k1/2);k3=dTdlnp(g[i]+h/2,t+h*k2/2);k4=dTdlnp(g[i]+h,t+h*k3)
        P[i+1]=t+h*(k1+2*k2+2*k3+k4)/6
    x=-np.log(p)
    if coarse:
        # diagnostic: same levels as the data, trapezoid on clipped buoyancy
        k=p<=pl; xs=-np.log(p[k])
        pt=np.interp(xs,-g,P); B=tv(pt,rs(p[k],pt))-tv(T[k],r[k])
        b=np.maximum(B,0); return RD*float(np.sum(.5*(b[1:]+b[:-1])*np.diff(xs))),pl,Tl
    B=tv(P,rs(np.exp(g),P))-tv(np.interp(-g,x,T),np.interp(-g,x,r))
    b=np.maximum(B,0)
    return RD*float(np.sum(.5*(b[1:]+b[:-1])*np.diff(-g))),pl,Tl
def theta_e(p,T,r):
    e=p*r/(EPS+r); L=2840/(3.5*np.log(T)-np.log(e/100)-4.805)+55
    th=T*(1e5/p)**(.2854*(1-.28*r))
    return th*np.exp((3.376/L-.00254)*1e3*r*(1+.81*r))
def ml_mu(p,T,q,ps):
    """p Pa descending; q specific humidity; ps Pa. Returns dict."""
    r=q/(1-q); th=T*(1e5/p)**KAP
    pf=np.linspace(p[0],ps-1e4,400)
    mean=lambda a: float(np.trapezoid(np.interp(-pf,-p,a),pf)/(pf[-1]-pf[0]))
    mt,mr=mean(th),mean(r); p0=p[0]; T0=mt*(p0/1e5)**KAP
    k=np.flatnonzero(p>=ps-3e4); i=k[np.argmax(theta_e(p[k],T[k],r[k]))]
    out={}
    for name,(a,b,c) in {'MLCAPE':(p0,T0,mr),'MUCAPE':(p[i],T[i],r[i])}.items():
        val,pl,Tl=integrate(p,T,r,b,c,a)
        co=integrate(p,T,r,b,c,a,coarse=True)[0]
        out[name]=dict(value=val,start_p=float(a/100),start_T=float(b),start_r=float(c),lcl_p=float(pl/100),coarse_diag=co)
    return out
