import numpy as np
from scipy.signal import resample_poly

def peak(x):
    return np.maximum(np.max(x,axis=0),-np.min(x,axis=0))

def decimate(response, drift, d):
    z=resample_poly(response,1,d,axis=0,padtype='line').astype('<f4')
    ref=peak(response[:,drift]); got=peak(z[:,drift])
    err=np.divide(abs(got-ref),ref,out=np.zeros_like(ref),where=ref>0)
    err[(ref==0)&(got!=0)]=np.inf
    return z,err

def training_read(path,n,nt):
    # Pilot reference reader; no training or normalization fitted here.
    x=np.load(path,allow_pickle=False,mmap_mode='r')
    if x.dtype!=np.dtype('<f4') or x.shape!=(nt,2*n+1) or not np.isfinite(x).all():
        raise ValueError(f'invalid response array {path}')
    return x[:,:n],x[:,n:2*n],x[:,-1]

def wind_sample(measured,z,dt,seed,band_values=False):
    # Per-floor force PSD with measured mean/variance as scale; longitudinal
    # Kaimal shape S(f) proportional to (1+6 f L/U)^(-5/3).
    # Davenport amplitude coherence, with exponential decay 10 (assumption).
    rng=np.random.default_rng(seed); U=30.; L=0.7*np.asarray(z); n=len(measured)-1
    f=np.fft.rfftfreq(n,dt); dz=abs(z[:,None]-z[None,:]); df=f[1]
    s=4*L/U/(1+6*f[:,None]*L/U)**(5/3)
    s*=np.var(measured[:-1],axis=0)/(s[1:-1].sum(axis=0)*df)
    c=np.zeros((len(f),len(z)),complex)
    # Coherence shape is proportional on equidistant levels; use exact
    # AR(1) factor for exp(-decay*f*|dz|/U), allowing nonuniform spacing.
    e=(rng.standard_normal(c.shape)+1j*rng.standard_normal(c.shape))/np.sqrt(2)
    c[:,0]=e[:,0]
    for j in range(1,len(z)):
        r=np.exp(-10*f*dz[j,j-1]/U)
        c[:,j]=r*c[:,j-1]+np.sqrt(1-r*r)*e[:,j]
    c*=np.sqrt(s*n/(2*dt)); c[[0,-1]]=0
    x=np.fft.irfft(c,n=n,axis=0)+np.mean(measured[:-1],axis=0)
    psd=2*dt/n*abs(np.fft.rfft(x-x.mean(axis=0),axis=0))**2
    # Aggregate energy in log-spaced bands before log-averaging ratios.
    ratios=[]; powers=[]; targets=[]
    for a,b in zip(np.geomspace(.01,2,17)[:-1],np.geomspace(.01,2,17)[1:]):
        sel=(f>=a)&(f<b)
        if not np.any(sel): raise ValueError('empty PSD bin')
        powers.append(psd[sel].sum(axis=0)*df); targets.append(s[sel].sum(axis=0)*df)
        ratios.append(psd[sel].sum(axis=0)/s[sel].sum(axis=0))
    ratio=np.exp(np.mean(np.log(ratios),axis=0))
    vals=np.vstack((x,x[:1]))
    if band_values: return vals,np.asarray(powers),np.asarray(targets)
    return vals,ratio
