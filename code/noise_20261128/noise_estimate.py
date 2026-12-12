#!/usr/bin/env python3
"""R50.1 (#9f22f6a4 item 3): statistical noise of the composite error R for a 30-cycle window, from existing runs.
Metric functions are imported verbatim from M/scripts/analyze_c.py (same R definition as all L26.11 verdicts).
Two estimates:
 (A) block method: split each run's statistics window into consecutive blocks of n cycles (n = 5, 7.5, 10, 15, 30),
     compute R per block, take the across-block std s(n); compare with 1/sqrt(n) scaling and read s(30).
 (B) integral time scale tau of Cd(t) and of the centreline U(t) at x/D = 1.5 (spanwise mean), N_eff = T / (2 tau)
     for a 30-cycle window.
usage: noise_estimate.py <ts root> <lyn csv> <out.json>"""
import sys, json, types, numpy as np
src = open(__file__.replace('noise_20261128/noise_estimate.py', 'M/scripts/analyze_c.py')).read()
funcs = src.split("res = {}")[0]
root, lyn_csv, outp = sys.argv[1:4]
g = {}; sys_argv = sys.argv; sys.argv = ['x', root, lyn_csv, 'x', 'x']
exec(funcs, g); sys.argv = sys_argv
import functools
g['load_forces'] = functools.lru_cache(None)(g['load_forces']); g['load_probes'] = functools.lru_cache(None)(g['load_probes'])
RUNS = {'M1': (151.5, 606.1, 'medium Δmax'), 'M2': (227.3, 681.9, 'medium SLA'), 'M3': (227.3, 681.9, 'medium Δ_R v3'),
        'C_M1': (151.5, 606.1, 'coarse Δmax'), 'C_M3': (227.3, 681.9, 'coarse Δ_R v3'), 'C_M3p': (227.3, 681.9, 'coarse Δ_R paper')}
out = {}
for run, (a, b, lab) in RUNS.items():
    if g['pp'](run) is None: out[run] = 'missing'; continue
    full = g['metrics'](run, a, b); St = full['St']; P = 1 / St
    rec = {'label': lab, 'St': St, 'R_full': full['R'], 'blocks': {}}
    for n in (5, 7.5, 10, 15, 30):
        L = n * P; k = int((b - a) // L); Rs = []
        for i in range(k):
            m = g['metrics'](run, a + i * L, a + (i + 1) * L)
            if m['Lr_rear'] is not None and np.isfinite(m['R']): Rs.append(m['R'])
        rec['blocks'][str(n)] = {'n_blocks': k, 'n_valid': len(Rs), 'R': Rs, 'std': float(np.std(Rs, ddof=1)) if len(Rs) > 1 else None}
    fc = g['load_forces'](run); m = (fc[:, 0] > a) & (fc[:, 0] <= b); t, cd = fc[m, 0], fc[m, 1]
    pos, pr = g['load_probes'](run); mp = (pr[:, 0] > a) & (pr[:, 0] <= b); tp = pr[mp, 0]
    sel = np.isclose(pos[:, 0], pos[np.argmin(abs(pos[:, 0] - 1.5)), 0]); up = pr[mp, 1:][:, sel].mean(1)
    def tau(t, x):
        x = x - x.mean(); dt = np.median(np.diff(t)); n = len(x)
        f = np.fft.rfft(x, 2 * n); ac = np.fft.irfft(f * np.conj(f))[:n]; ac /= ac[0]
        z = np.argmax(ac < 0) if np.any(ac < 0) else n      # integrate to the first zero crossing
        return float(np.sum(ac[:z]) * dt)
    T30 = 30 * P
    for name, tt, xx in (('Cd', t, cd), ('U_x1.5', tp, up)):
        ti = tau(tt, xx); rec['tau_' + name] = ti; rec['Neff30_' + name] = T30 / (2 * ti)
    out[run] = rec
json.dump(out, open(outp, 'w'), indent=1, default=float)
for r, v in out.items():
    if isinstance(v, str): print(r, v); continue
    print(r, v['label'], 'R %.4f' % v['R_full'], {n: (b['n_valid'], None if b['std'] is None else round(b['std'], 4)) for n, b in v['blocks'].items()},
          'tauCd %.2f Neff30 %.0f | tauU %.2f Neff30 %.0f' % (v['tau_Cd'], v['Neff30_Cd'], v['tau_U_x1.5'], v['Neff30_U_x1.5']))
