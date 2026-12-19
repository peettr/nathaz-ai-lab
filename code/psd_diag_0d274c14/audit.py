import hashlib, json, random
from pathlib import Path
import numpy as np
from scipy.signal import periodogram, welch, get_window
from scipy.stats import t
from pilot_io import wind_sample

# Scale cancels exactly per floor; no measured force records are needed.
seed0=26331251; dt=.002; n=300000; fs=1/dt
z=np.round(np.arange(1,6)*random.Random(2633125).uniform(3.2,4.2),8)
f=np.fft.rfftfreq(n,dt); df=f[1]; L=.7*z; U=30.
s=4*L/U/(1+6*f[:,None]*L/U)**(5/3)
s/=s[1:-1].sum(axis=0)*df
measured=np.broadcast_to(np.resize(np.array([-1.,1.]),n+1)[:,None],(n+1,len(z)))
edges=np.geomspace(.01,2,17)
masks=[(f>=a)&(f<b) for a,b in zip(edges[:-1],edges[1:])]
bands=[(.01,.1),(.1,.5),(.5,2)]

def run(seed, audit=False):
    x,r=wind_sample(measured,z,dt,seed); x=x[:-1]; xc=x-x.mean(axis=0)
    p=2*dt/n*abs(np.fft.rfft(xc,axis=0))**2
    raw=np.array([p[m].sum(0)/s[m].sum(0) for m in masks]); g=np.exp(np.log(raw).mean())
    assert np.allclose(np.exp(np.log(raw).mean(0)),r,rtol=1e-12)
    row=dict(seed=seed,gate=float(g),bands=[(p[(f>=a)&(f<b)].sum(0)/s[(f>=a)&(f<b)].sum(0)).tolist() for a,b in bands])
    if audit:
        _, pbox=periodogram(x,fs,axis=0,window='boxcar',scaling='density',detrend='constant')
        fw,pw=welch(x,fs,axis=0,window='hann',nperseg=65536,noverlap=32768,scaling='density',detrend='constant')
        # Independently reconstruct Hann density with explicit window energy & one-sided factors.
        nd=65536; w=get_window('hann',nd); blocks=np.stack([x[a:a+nd] for a in range(0,n-nd+1,nd//2)])
        blocks=(blocks-blocks.mean(1,keepdims=True))*w[None,:,None]; check=abs(np.fft.rfft(blocks,axis=1))**2/(fs*np.dot(w,w)); check[:,1:-1]*=2
        assert np.allclose(check.mean(0),pw,rtol=2e-12,atol=1e-14)
        row.update(gate_floor=r.tolist(),parseval_max_abs=float(np.max(abs(pbox.sum(0)*df-xc.var(0)))),boxcar_max_abs=float(np.max(abs(pbox-p))),welch_segments=len(blocks),welch_win_power=float(np.dot(w,w)/nd),welch_df=float(fw[1]),welch_bands=[(pw[(fw>=a)&(fw<b)].sum(0)/np.column_stack([np.interp(fw,f,s[:,j]) for j in range(len(z))])[(fw>=a)&(fw<b)].sum(0)).tolist() for a,b in bands])
    return row,raw

def stats(v):
    v=np.asarray(v); m=v.mean(); sd=v.std(ddof=1); h=t.ppf(.975,len(v)-1)*sd/np.sqrt(len(v))
    return dict(mean=float(m),sd=float(sd),ci95=[float(m-h),float(m+h)],p=dict(zip(['0','5','25','50','75','95','100'],np.percentile(v,[0,5,25,50,75,95,100]).tolist())))

orig,_=run(seed0,True); assert abs(orig['gate']-.8998785384970737)<1e-10,orig
rows=[]; bins=[]
for seed in range(930100,930150):
    row,raw=run(seed);rows.append(row);bins.append(raw)
bins=np.array(bins); vals=np.array([r['gate'] for r in rows]); band_arr=np.array([r['bands'] for r in rows]);
out=dict(source_sha256=hashlib.sha256(Path('/content/pilot_io.py').read_bytes()).hexdigest(),z=z.tolist(),dt=dt,n=n,df=df,nyquist=float(f[-1]),bin_counts=[int(m.sum()) for m in masks],band_counts=[int(((f>=a)&(f<b)).sum()) for a,b in bands],original=orig,seed_rows=rows,gate=stats(vals),arithmetic_paired=stats(bins.mean((1,2))),pooled_before_log=float(np.exp(np.log(bins.mean(0)).mean())),band_mean_by_floor=band_arr.mean(0).tolist(),rank_le_original=int(sum(vals<=orig['gate'])),below_0p9=int(sum(vals<.9)),above_1p1=int(sum(vals>1.1)))
with open('/content/psd_diag.json','x') as fo: json.dump(out,fo,indent=2,allow_nan=False)
print(json.dumps({k:v for k,v in out.items() if k!='seed_rows'},ensure_ascii=False),flush=True)
