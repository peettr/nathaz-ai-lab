#!/usr/bin/env python3
"""R50.1 spanwise stage A criteria v1.2 (frozen 12-01): thresholds, T=250 reachability, and the continuation rule
v1.2a (Liang Hu 12-01 chose b): on trigger, the two runs of the triggered grid AND reference A0 are extended to ~720 cycles; A0 extended at most once.
5 decision metrics (rho(1D) descriptive only, Liang Hu 12-01) x 4 comparisons -> Bonferroni 0.05/40 two-sided.
Noise: R50.6 step-1 report v2 sec.2 per-run SE at 30 cycles (main = Z2/A0; coarse-H = pessimistic Z3/Z4, main = optimistic).
C_L,rms and C_D scale N^-1/2; St not extrapolated, x1.8. Cost: v1.1 stage-A table (lower bound, pre short-test)."""
import json, numpy as np
from scipy.stats import t, norm
s30 = {'CLrms': (0.0261, 0.0486), 'CD': (0.0080, 0.0137), 'St': (0.0027, 0.0036)}
E = {'CLrms': 0.05, 'CD': 0.03, 'St': 0.003}
NCMP = 5 * 4; ALPHA = 0.05 / (2 * NCMP)
def welch(s1, k1, s2, k2):
    v = s1**2 + s2**2
    return v**0.5, v**2 / (s1**4 / (k1 - 1) + s2**4 / (k2 - 1))
def p_equiv(sd, c, Eb, D=0.0):  # P(|Dhat| + c sd <= E) for true D, Dhat ~ N(D, sd)
    w = Eb - c * sd
    return 0.0 if w <= 0 else float(norm.cdf((w - D) / sd) - norm.cdf((-w - D) / sd))
out = {'n_comparisons': NCMP, 'alpha_one_side': ALPHA, 'rows': []}
for label, Trun, TA0 in (('T250_both', 250, 250), ('continuation_run720_A0_720', 720, 720), ('old_v1.2_run720_A0_250_not_executed', 720, 250)):
    for m, (sm, sc) in s30.items():
        for noise, sr in (('coarseH_pessimistic', sc), ('main_optimistic', sm)):
            k1, k2 = round(Trun / 5), round(TA0 / 5)
            if m == 'St':
                sd, nu = welch(1.8 * sr, k1, 1.8 * sm, k2)   # not extrapolated
            else:
                sd, nu = welch(sr * (30 / Trun)**0.5, k1, sm * (30 / TA0)**0.5, k2)
            c = float(t.ppf(1 - ALPHA, nu))
            out['rows'].append({'case': label, 'metric': m, 'noise': noise, 'sigma_D': sd, 'nu_eff': nu, 'c': c,
                                'c_sigma_D': c * sd, 'E': E[m], 'equiv_reachable_D0': bool(c * sd < E[m]),
                                'P_equiv_if_D0': p_equiv(sd, c, E[m]), 'MDE80': (c + norm.ppf(0.8)) * sd})
# continuation cost: run cost at T=250 covers 270 cycles (20 discarded + 250); extension adds 470 cycles
cost250 = {'Z3': (2.6e4, 3.0e4), 'Z4': (1.3e4, 1.5e4)}   # (dmax, dR) core-hours, v1.1 stage-A table
A0_days_250 = 47.0
ext = {}
for g, (a, b) in cost250.items():
    f = 470 / 270
    ext[g] = {'extra_core_h_dmax': a * f, 'extra_core_h_dR': b * f, 'extra_core_h_both': (a + b) * f,
              'extra_wall_days_single_node_approx': A0_days_250 * (a / 5.3e4) * f}
out['continuation_cost'] = ext
out['continuation_cost_both_grids'] = sum(v['extra_core_h_both'] for v in ext.values())
A0_cost250 = 5.3e4
out['A0_extension_core_h'] = A0_cost250 * 470 / 270
out['A0_extension_wall_days'] = A0_days_250 * 470 / 270
out['total_one_grid'] = {g: v['extra_core_h_both'] + out['A0_extension_core_h'] for g, v in ext.items()}
out['total_both_grids'] = out['continuation_cost_both_grids'] + out['A0_extension_core_h']
json.dump(out, open('reachability_v1_2a.json', 'w'), indent=1, default=float)
for r in out['rows']:
    print('%-28s %-6s %-20s sigD=%.5f nu=%.0f c=%.3f c*sd=%.4f E=%.3f P(eq|D0)=%.2f MDE80=%.4f' % (
        r['case'], r['metric'], r['noise'], r['sigma_D'], r['nu_eff'], r['c'], r['c_sigma_D'], r['E'], r['P_equiv_if_D0'], r['MDE80']))
for g, v in ext.items(): print(g, {k: round(x) for k, x in v.items()})
print('both grids', round(out['continuation_cost_both_grids']))
print('A0 ext', round(out['A0_extension_core_h']), 'days', round(out['A0_extension_wall_days']))
print('total one grid', {g: round(x) for g, x in out['total_one_grid'].items()}, 'both', round(out['total_both_grids']))
