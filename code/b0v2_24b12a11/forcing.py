import math, random, statistics
 # Match producer Python 3.12 compensated float sum.
DT,G=.002,9.80665

def spectral(a, p):
    w = 2*math.pi/p
    k, c = w*w, .10*w
    ken = k+4/DT**2+2*c/DT
    u = v = peak = 0.
    acc = -a[0]
    for ground in a[1:]:
        prev = u
        u = (-ground + (4*u/DT**2+4*v/DT+acc) + c*(2*u/DT+v))/ken
        v, acc = 2*(u-prev)/DT-v, 4*(u-prev)/DT**2-4*v/DT-acc
        peak = max(peak, abs(u))
    return peak*k


def earthquake(seed):
    rng = random.Random(seed)
    ps = [.10 + .96*i/32 for i in range(33)]
    target = [G*(.4+.6*p/.12 if p<.12 else min(1., .6/p)) for p in ps]
    # White-noise driven oscillator filter bank, followed by a 5/20/5 s envelope.
    # Iteratively weight the bands using pseudo-acceleration spectrum mismatch.
    n = round(30/DT)
    white = [rng.gauss(0,1) for _ in range(n+1)]
    env = [max(0.,min(1.,i*DT/5.,(30.-i*DT)/5.)) for i in range(n+1)]
    bands = []
    for p in ps:
        w = 2*math.pi/p
        r = math.exp(-.12*w*DT)
        ar = 2*r*math.cos(w*DT)
        b = []
        x = y = 0.
        for sample in white:
            x,y = sample+ar*x-r*r*y,x
            b.append(x)
        rms = math.sqrt(sum(x*x for x in b)/len(b))
        bands.append([x/rms for x in b])
    weights = [1. for _ in ps]
    for _ in range(4):
        a = [env[i]*sum(w*x[i] for w,x in zip(weights,bands)) for i in range(n+1)]
        ratios = [spectral(a,p)/s for p,s in zip(ps,target)]
        weights = [w*min(3.,max(.3,1/r))**.5 for w,r in zip(weights,ratios)]
    # Fit average spectrum in the approved band and retain all pointwise ratios.
    mean = statistics.mean(ratios)
    a = [x/mean for x in a]
    ratios = [spectral(a,p)/s for p,s in zip(ps,target)]
    avg = statistics.mean(ratios)
    if not .9 <= avg <= 1.3:
        raise RuntimeError(f'spectrum ratio gate: {avg}')
    return a + [0.]*round(10/DT), {'periods_s':ps,'ratios':ratios,'mean_ratio':avg,'pga_m_s2':max(abs(x) for x in a),'seed':263301,'forcing_s':30,'response_s':40,'damping_ratio':.05}
import numpy as np,csv,hashlib
from pathlib import Path
from scipy.interpolate import interp1d
from pilot_io import wind_sample
WIND_SHA="2f8bf5fbe9b7e149a42bbb8e6a7f08e54a55e6a224b333b8852944b357ba4172"
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def load_wind():
    p = Path('floor_loads.csv')
    if digest(p) != WIND_SHA:
        raise ValueError('wind SHA mismatch')
    with p.open() as f:
        r = csv.DictReader(f)
        a = np.array([[float(row[k]) for k in ['time']+[f'L{i}_Fx_N' for i in range(1,11)]] for row in r])
    if a.shape != (60000,11) or not np.isfinite(a).all() or np.max(abs(a[:,0]-np.arange(60000)/500)) > 1e-9:
        raise ValueError('invalid wind inventory')
    return a


def force_data(kind, raw, g, graph, nodes, eq):
    n=len(nodes)
    if kind=='EQ':
        return np.asarray(eq)[:,None]
    H=graph['xy'][nodes[-1]][1]
    ts=(H/.9)*(8.582/30.)
    t=np.arange(round(600/DT)+1)*DT
    # Split the source's ten normalized height strips by exact overlap with
    # target floors. Column sums of this overlap conserve each source strip.
    lo=np.arange(n)[:,None]/n
    slo=np.arange(10)[None,:]/10
    overlap=10*np.maximum(0.,np.minimum(lo+1/n,slo+.1)-np.maximum(lo,slo))
    if not np.allclose(overlap.sum(axis=0),1):
        raise ValueError('wind strip overlap not conservative')
    fs=(30/8.582)**2*(6/.225)
    return interp1d(raw[:,0]*ts,(raw[:,1:]@overlap.T)*fs,axis=0,bounds_error=True)(t)


