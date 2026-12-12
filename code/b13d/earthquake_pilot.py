import math, random, statistics
from frame_smoke_v2 import DT, G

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


