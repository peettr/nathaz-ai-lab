import numpy as np,math
from scipy.linalg import eigh
DT=.01
def coefficients(dt,K,c):
    # F' + (K/c)F = K * endpoint_relative_velocity. Exact update for
    # velocity interpolated linearly between two Newmark time levels.
    x=dt*K/c; rho=math.exp(-x)
    if x<1e-4:
        w0=K*dt*(.5-x/3+x*x/8-x**3/30)
        w1=K*dt*(.5-x/6+x*x/24-x**3/120)
    else:
        u=-math.expm1(-x)/x
        w0=c*(u-rho); w1=c*(1-u)
    return rho,w0,w1


def reduced(kind,graph,model,nodes,a,beta,load,b,K,c):
    lam,q=eigh(model['Kr'],model['Mr']); T=model['T']@q
    if min(lam)<=0: raise ValueError('invalid CB eigenvalues')
    idx={key:k for k,key in enumerate(model['dofs'])}
    p=b@T; out=T[[idx[j,0] for j in nodes]]
    flags=np.array([axis==0 for _,axis in model['dofs']]); base_row=-(flags@model['K']@T)
    if kind=='EQ': f=-(T.T@(model['M_diag']*flags))[:,None]
    else: f=np.column_stack([sum(graph['weights'][j]*T[idx[j,0]] for j,_ in graph['floors'][k]) for k in range(1,len(nodes)+1)])
    applied=[邮箱]
    rho,w0,w1=coefficients(DT,K,c); h=DT/2; damp=a+beta*lam
    inv=1/(1+h*damp+h*h*lam); pinv=p*inv
    sherman=h*w1/(1+h*w1*np.dot(p,pinv))
    x=np.zeros(len(lam)); v=x.copy(); z=x.copy(); branch=0.
    hist=np.zeros((len(load),len(lam))); branches=np.zeros(len(load))
    for k in range(1,len(load)):
        xp=x+DT*v+h*h*z; vp=v+h*z
        bp=rho*branch+w0*np.dot(p,v)+w1*np.dot(p,vp)
        rhs=inv*(applied[k]-damp*vp-lam*xp-p*bp)
        z=rhs-sherman*pinv*np.dot(p,rhs)
        v=vp+h*z; x=xp+h*h*z; branch=bp+w1*h*np.dot(p,z)
        hist[k]=x; branches[k]=branch
    u=[邮箱]
    # Horizontal branch reaction contributes only at a fixed endpoint.
    return u,branches/c  # series dashpot velocity, not total endpoint speed


