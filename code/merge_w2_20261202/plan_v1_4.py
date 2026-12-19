#!/usr/bin/env python3
"""R50.1 merged-test criteria v1.4: thresholds, reachability (T=60, fixed T2=150) and cost/wall-time.
8 comparisons (A1,A3 vs A0; A2,A4 vs B0; B0-A0, A2-A1, A4-A3, C2-C1) x 5 metrics = 40 two-sided tests.
Two looks, Bonferroni alpha1=0.01 (look 1, T=60), alpha2=0.04 (look 2, fixed T2=150) -> FWER<=0.05.
Noise: R50.6 step-1 v2 per-run SE at 30 cycles (same table as reachability_v1_2a.py), N^-1/2 for CLrms/CD, St not extrapolated x1.8.
Cost: short run 1854248 (W2-40 Dmax t1.5-2: dt 0.0005542691, 1.5824 s/step, 48 cores); grids scaled by cell count, same dt assumed."""
import json
from scipy.stats import t, norm
M = 8 * 5
LOOKS = {'look1_T60': (0.01, 60), 'look2_T150_fixed': (0.04, 150)}
BLOCK = 5            # cycles per block
s30 = {'CLrms': (0.0261, 0.0486), 'CD': (0.0080, 0.0137), 'St': (0.0027, 0.0036)}
E = {'CLrms': 0.05, 'CD': 0.03, 'St': 0.003}
def welch(s1, k1, s2, k2):
    v = s1**2 + s2**2
    return v**0.5, v**2 / (s1**4/(k1-1) + s2**4/(k2-1))
def p_equiv(sd, c, Eb):
    w = Eb - c*sd
    return 0.0 if w <= 0 else float(norm.cdf(w/sd) - norm.cdf(-w/sd))
out = {'n_tests': M, 'looks': {}, 'reach': [], 'cost': {}}
for name, (a, T) in LOOKS.items():
    k = T // BLOCK; nu = 2*(k-1)
    out['looks'][name] = {'alpha': a, 'T': T, 'k': k, 'nu_ref': nu, 'c_ref': float(t.ppf(1 - a/(2*M), nu)),
                          'c_nu_min': float(t.ppf(1 - a/(2*M), k-1))}
    for m, (sm, sc) in s30.items():
        for noise, sr in (('pessimistic_coarseH', sc), ('optimistic_main', sm)):
            if m == 'St': sd, nuw = welch(1.8*sr, k, 1.8*sm, k)
            else: sd, nuw = welch(sr*(30/T)**0.5, k, sm*(30/T)**0.5, k)
            c = float(t.ppf(1 - a/(2*M), nuw))
            out['reach'].append({'look': name, 'metric': m, 'noise': noise, 'sigma_D': sd, 'nu': nuw, 'c': c,
                'c_sigma_D': c*sd, 'E': E[m], 'P_inbound_if_D0': p_equiv(sd, c, E[m]) if m != 'St' else None,
                'detect80_effect': (c + norm.ppf(0.8))*sd})
# cost
DT, SPS, CORES = 0.0005542691, 1.5824, 48
cells = {'W2-40': 4418560, 'W2-20': 2209280, 'W2-10': 1104640, 'W2c': 840200}
R = {'W2-40': 3, 'W2-20': 2, 'W2-10': 2, 'W2c': 2}
for St in (0.132*0.9, 0.132, 0.132*1.1):
    base = (1/St)/DT*SPS*CORES/3600            # core-h per cycle on W2-40
    rows = {}; tot1 = tot2 = 0; nodeh1 = 0
    for g, n in cells.items():
        f = n/cells['W2-40']; ch = base*f
        prec = 80*St                              # precursor cycles to t_s = 80
        arm1 = 20 + R[g]*(5 + 60/R[g])            # spin-up + replicas to T=60
        arm2 = 90                                 # extra stats cycles to T2=150
        c1 = ch*(prec + 2*arm1); c2 = ch*2*arm2
        chain_days = ch/CORES*(prec + 20 + 5 + 60/R[g])/24
        rows[g] = {'corecycle': ch, 'look1_core_h': c1, 'look2_extra_core_h': c2, 'longest_chain_days_look1': chain_days,
                   'look2_extra_chain_days': ch/CORES*(90/R[g])/24}
        tot1 += c1; tot2 += c2; nodeh1 += c1/CORES
    out['cost']['St=%.4f' % St] = {'grids': rows, 'look1_total_core_h': tot1, 'look2_extra_core_h': tot2,
        'look1_node_days': nodeh1/24, 'look1_wall_days_if_5_nodes_lowerbound': nodeh1/24/5,
        'look1_wall_days_if_10_nodes_lowerbound': nodeh1/24/10}
json.dump(out, open('plan_v1_4.json', 'w'), indent=1, default=float, ensure_ascii=False)
for k, v in out['looks'].items(): print(k, {a: round(b, 4) if isinstance(b, float) else b for a, b in v.items()})
for r in out['reach']:
    print('%-17s %-6s %-20s sd=%.4f c=%.3f c*sd=%.4f E=%.3f P=%s det80=%.4f' % (r['look'], r['metric'], r['noise'], r['sigma_D'], r['c'], r['c_sigma_D'], r['E'], None if r['P_inbound_if_D0'] is None else round(r['P_inbound_if_D0'], 3), r['detect80_effect']))
for s, v in out['cost'].items():
    print(s, 'look1 %.0f  look2+ %.0f  node-days %.1f  wall5 %.1f wall10 %.1f' % (v['look1_total_core_h'], v['look2_extra_core_h'], v['look1_node_days'], v['look1_wall_days_if_5_nodes_lowerbound'], v['look1_wall_days_if_10_nodes_lowerbound']),
          {g: (round(r['corecycle']), round(r['longest_chain_days_look1'], 1)) for g, r in v['grids'].items()})
