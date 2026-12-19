#!/usr/bin/env python3
"""R50.1 spanwise stage A criteria v1.1: Bonferroni threshold and reachability table (programmatic).
Noise assumption: R50.6 step-1 report v2 sec.2 (per-run standard error at 30 cycles): main = O main grid assumption,
coarse = coarse-H true value (used for Z3/Z4 arms; Z2 reference uses main). C_L,rms and C_D scale as N^-1/2;
St is NOT extrapolated and its sigma_D is multiplied by 1.8 (criteria v1.1 sec.2)."""
import json, numpy as np
from scipy.stats import t
s30 = {'CLrms': (0.0261, 0.0486), 'St': (0.0027, 0.0036), 'CD': (0.0080, 0.0137)}
E = {'CLrms': 0.05, 'St': 0.003, 'CD': 0.03}
T = 250; k = round(T / 5); nu = 2 * (k - 1)
c = float(t.ppf(1 - 0.05 / 48, nu)); c_lo = float(t.ppf(1 - 0.05 / 48, k - 1))
out = {'c_nu98': c, 'c_nu49': c_lo, 'rows': []}
for m, (sm, sc) in s30.items():
    for arm, sb in (('Z2-ref vs Z2-ref-like (main noise both)', sm), ('Z3/Z4 vs Z2 (coarse vs main)', sc)):
        f = 1.8 if m == 'St' else 1.0
        sd30 = f * np.sqrt(sm**2 + sb**2)
        sdT = sd30 if m == 'St' else sd30 * np.sqrt(30 / T)
        lower = c * sdT
        if m == 'St': T80 = float('inf') if (c + 1.2816) * sd30 > E[m] else 0
        else: T80 = 30 * ((c + 1.2816) * sd30 / E[m]) ** 2
        mde80 = (c + 0.8416) * sdT
        out['rows'].append({'metric': m, 'arm': arm, 'sigma_D_T250': sdT, 'c_sigma_D': lower, 'E': E[m],
                            'keep_reachable_even_if_D0': bool(lower < E[m]), 'T_80pct_equivalence': T80, 'MDE80_T250': mde80})
json.dump(out, open('reachability_v1_1.json', 'w'), indent=1, default=float)
print('c(nu=98)=%.3f c(nu=49)=%.3f' % (c, c_lo))
for r in out['rows']:
    print('%-6s %-40s sigD=%.4f c*sigD=%.4f E=%.3f reach=%s T80=%s MDE80=%.4f' % (r['metric'], r['arm'], r['sigma_D_T250'], r['c_sigma_D'], r['E'], r['keep_reachable_even_if_D0'],
          'inf' if r['T_80pct_equivalence'] == float('inf') else round(r['T_80pct_equivalence']), r['MDE80_T250']))
