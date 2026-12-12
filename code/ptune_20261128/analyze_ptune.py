#!/usr/bin/env python3
"""R50.1 pressure-solver short test: per variant, mean wall time per step over steps 101-600 (ExecutionTime differences),
mean pressure iterations per step (sum of 'Solving for p' No Iterations), and Cd/Cl differences vs V0 on the common
time stamps (criteria in EXPERIMENT_CARD.md, written 11-28 09:55). usage: analyze_ptune.py <dir with V*/log.pimpleFoam and V*/coefficient.dat>"""
import sys, re, json, numpy as np
root = sys.argv[1]; out = {}
for V in ('V0', 'V1', 'V2', 'V3'):
    try: log = open(f'{root}/{V}/log.pimpleFoam').read().split('\nTime = ')[1:]
    except FileNotFoundError: out[V] = 'missing'; continue
    ex = [float(re.search(r'ExecutionTime = ([\d.e+]+)', b).group(1)) for b in log if 'ExecutionTime' in b]
    pit = [sum(int(x) for x in re.findall(r'Solving for p, .*?No Iterations (\d+)', b)) for b in log if 'ExecutionTime' in b]
    n = len(ex); s = (ex[-1] - ex[99]) / (n - 100) if n > 120 else float('nan')
    c = np.loadtxt(f'{root}/{V}/coefficient.dat', comments='#')
    h = [l for l in open(f'{root}/{V}/coefficient.dat') if l.startswith('#')][-1][1:].split('\t'); h = [x.strip() for x in h]
    out[V] = {'steps': n, 's_per_step_101_600': s, 'p_iter_per_step': float(np.mean(pit[100:])) if n > 120 else None,
              't': c[:, 0], 'Cd': c[:, h.index('Cd')], 'Cl': c[:, h.index('Cl')]}
b = out['V0']; res = {}
for V, o in out.items():
    if isinstance(o, str): res[V] = o; continue
    t0, i0, i1 = np.intersect1d(np.round(b['t'], 7), np.round(o['t'], 7), return_indices=True)
    cd0 = b['Cd'][i0].mean()
    res[V] = {'steps': o['steps'], 's_per_step': o['s_per_step_101_600'], 'p_iter_per_step': o['p_iter_per_step'],
              'speedup_vs_V0': b['s_per_step_101_600'] / o['s_per_step_101_600'],
              'dCd_mean_rel': abs(o['Cd'][i1].mean() - cd0) / cd0, 'dCl_max_over_Cd': float(np.max(np.abs(o['Cl'][i1] - b['Cl'][i0])) / cd0),
              'n_common': int(len(t0)), 'mean_Cd': float(o['Cd'][i1].mean())}
    res[V]['same_result'] = bool(res[V]['dCd_mean_rel'] < 0.01 and res[V]['dCl_max_over_Cd'] < 0.01)
json.dump(res, open(f'{root}/ptune_result.json', 'w'), indent=1, default=float)
for V, r in res.items(): print(V, r)
