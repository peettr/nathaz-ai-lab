"""Colab CPU only, loads not structures. Frozen F125 geometry, unit scale."""
import csv
import hashlib
import json
import random
from pathlib import Path

import numpy as np
from scipy.stats import chi2
from pilot_io import wind_sample


def main():
    dt = .002
    n = 300000
    f = np.fft.rfftfreq(n, dt)
    edges = [.02, .04, .08, .16, .32, .64, 1.28, 2.]
    masks = [(f >= lo) & ((f < hi) if i < len(edges)-2 else (f <= hi))
             for i, (lo, hi) in enumerate(zip(edges, edges[1:]))]
    counts = [int(m.sum()) for m in masks]
    assert min(counts) >= 10
    # One marginal interval per band, 0.001 family alpha across bands only.
    q = .001 / (2 * len(masks))
    bands = []
    for lo, hi, k in zip(edges, edges[1:], counts):
        df = 2 * k * 9
        bands.append(dict(lo=lo, hi=hi, lines=k, dof=df,
                          lower=float(chi2.ppf(q, df)/df), upper=float(chi2.ppf(1-q, df)/df)))
    z = np.round(np.arange(1, 6)*random.Random(2633125).uniform(3.2, 4.2), 8)
    s = (4*.7*z/30)/(1+6*f[:, None]*.7*z/30)**(5/3)
    s /= s[1:-1].sum(axis=0)*f[1]
    target = np.array([s[m].sum(axis=0) for m in masks])
    measured = np.broadcast_to(np.resize(np.array([-1., 1.]), n+1)[:, None], (n+1, len(z)))
    seeds = list(range(932000, 932200))
    original = wind_sample(measured, z, dt, 26331251)[1]
    assert abs(float(np.exp(np.log(original).mean())) - .8998785384970737) < 1e-10
    accum = []
    for i, seed in enumerate(seeds):
        x = wind_sample(measured, z, dt, seed)[0][:-1]
        psd = 2*dt/n * abs(np.fft.rfft(x-x.mean(axis=0), axis=0))**2
        accum.append(np.array([psd[m].sum(axis=0) for m in masks])/target)
        if (i+1)%20 == 0:
            print('completed', i+1, flush=True)
    arr = np.array(accum)
    assert arr.shape == (200, len(bands), 5) and np.isfinite(arr).all()
    mean = arr.mean(axis=0)
    ok = bool(((mean >= .95) & (mean <= 1.05)).all())
    for b, ratios, se in zip(bands, mean, arr.std(axis=0, ddof=1)/np.sqrt(len(seeds))):
        b['ratio'] = ratios.tolist()
        b['mc_se'] = se.tolist()
    with Path('psd_verify.json').open('x') as out:
        json.dump(dict(pass_implementation=ok, bands=bands, seeds=seeds, dt=dt, n=n,
                       generator_sha256=hashlib.sha256(Path('pilot_io.py').read_bytes()).hexdigest(),
                       z=z.tolist(), rows=arr.tolist()), out, indent=2, allow_nan=False)
    with Path('psd_verify.csv').open('x') as out:
        w = csv.writer(out)
        w.writerow(['lo_hz','hi_hz','lines','dof_9','gate_lower','gate_upper', *[f'floor_{i}' for i in range(1,6)]])
        for b in bands:
            w.writerow([b[k] for k in ['lo','hi','lines','dof','lower','upper']] + b['ratio'])
    print('200 samples complete; implementation pass:', ok, flush=True)


if __name__ == '__main__':
    main()
