import csv
import numpy as np

def load_bands(path):
    with open(path,newline='') as f:
        rows=[{k:float(v) for k,v in row.items()} for row in csv.DictReader(f)]
    if len(rows)!=7 or any(r['samples']!=9 or r['lines_per_sample']<10 or r['dof']!=18*r['lines_per_sample'] for r in rows):
        raise ValueError('invalid frozen bands')
    return rows

def wide_setup(raw,z,dt,bands):
    n=len(raw)-1
    if n%2 or not np.isclose(n*dt,600.,rtol=0,atol=1e-8): raise ValueError('expected 600 s record with even FFT length')
    f=np.fft.rfftfreq(n,dt); df=f[1]; L=.7*np.asarray(z); U=30.
    s=4*L/U/(1+6*f[:,None]*L/U)**(5/3)
    s*=np.var(raw[:-1],axis=0)/(s[1:-1].sum(axis=0)*df)
    masks=[]
    for r in bands:
        hi=(f<=r['hi_hz']) if r['upper_included'] else (f<r['hi_hz'])
        m=(f>=r['lo_hz']) & hi
        if m.sum()!=r['lines_per_sample']: raise ValueError('FFT bin count differs from freeze')
        masks.append(m)
    return masks,np.array([s[m].sum(axis=0)*df for m in masks])

def wide_power(vals,dt,masks):
    x=vals[:-1]; n=len(x); df=1/(n*dt)
    psd=2*dt/n*abs(np.fft.rfft(x-x.mean(axis=0),axis=0))**2
    return np.array([psd[m].sum(axis=0)*df for m in masks])

def evaluate(ratio,bands):
    lo=np.array([r['lower'] for r in bands])[:,None]; hi=np.array([r['upper'] for r in bands])[:,None]
    return bool(np.all((ratio>=lo)&(ratio<=hi)))
