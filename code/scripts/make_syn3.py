"""L26.3 ③ positive control (总控 #178e9869): synthetic mean_f3 target from a known sparse power-law template,
on the same high-rise geometry/directions, plus iid Gaussian noise at the J10 residual level.
Usage: python make_syn3.py tpu_stats.csv j10_out_dir out_csv noise_factor noise_seed  (v3: noise seed is an argument; factor 1, seed 2026 reproduces make_syn.py byte for byte)"""
import glob, json, sys
import numpy as np, pandas as pd
from common import load, split

TRUE = [  # (C_k, {var: exponent}); phi = 1, cos t, sin t, cos 2t, sin 2t; magnitudes from the J3 power-law baseline (mean_f3, H1)
    (1.876, {'xr': 0.15}),
    (-2.910, {'xh': -0.09, 'xa': -0.37}),
    (-2.029, {'xr': 0.15}),
    (0.434, {'xh': -0.25}),
    (0.943, {'xa': -0.37}),
]
VAR = {'xh': lambda d: d.xh, 'xr': lambda d: d.xr, 'xa': lambda d: d.xa / 0.2}


def a_k(d, k):
    C, e = TRUE[k]
    return C * np.prod([VAR[v](d).values ** p for v, p in e.items()], axis=0)


def clean(d):
    phi = [np.ones(len(d)), d.c1.values, d.s1.values, d.c2.values, d.s2.values]
    return sum(a_k(d, k) * phi[k] for k in range(5))


raw = pd.read_csv(sys.argv[1]); d = load(sys.argv[1])
sig = float(np.median([json.load(open(f))['rmse_test'] for f in glob.glob(f'{sys.argv[2]}/tpl_hr_mean_f3_H1_s*.json')]))
fac = float(sys.argv[4]) if len(sys.argv) > 4 else 1.0
nseed = int(sys.argv[5]) if len(sys.argv) > 5 else 2026
y = clean(d) + np.random.default_rng(nseed).normal(0, sig * fac, len(d))
raw['mean_f3_aw'] = y; raw.to_csv(sys.argv[3], index=False)
tr, _ = split(d, 'H1')
print('sigma', round(sig * fac, 4), 'factor', fac, 'rows', len(d), 'signal std', round(float(np.std(clean(d))), 4))
for k, (C, e) in enumerate(TRUE):   # effect of each variable over the H1 training geometry, other variables at their median
    for v in e:
        lo, hi = VAR[v](tr).min(), VAR[v](tr).max()
        f = lambda x: abs(C) * x ** e[v]
        print(f'a{k} {v}: effect {abs(f(hi) - f(lo)) * np.prod([np.median(VAR[w](tr)) ** p for w, p in e.items() if w != v]):.3f} = {abs(f(hi) - f(lo)) * np.prod([np.median(VAR[w](tr)) ** p for w, p in e.items() if w != v]) / (sig * fac):.1f} sigma')
