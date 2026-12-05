#!/usr/bin/env python3
"""R50.2 S0-c G0 后处理（S0c 计划 §B，方案 §3.2 判据原样）。
用法：g0_post.py <profiles.json> <g0_meta.json> <out.json>
- 目标剖面 = 入口剖面（解析）：U = u*/κ ln((z+z0)/z0)；ν_t,in = ν̃ fv1(χ)，ν̃ = κu*(z+z0)，χ = ν̃/ν + cR1·h_s/d，d = z + 0.03 h_s（Aupoix–Spalart 式 6/10/11，cR1 = 0.5，cv1 = 7.1）。
- 站：x0 与 x130，y≈0 一列，z ∈ [首层中心, 48 m]。
- MAPE_U = mean(|U−U_in|/U_in)；单点 = max(|U−U_in|/U_in)；MAPE_νt 同式；τ_w = (ν + ν_t,w)·U1/Δ，相对 u*²。
- 判据（方案 §3.2，阈值为假设）：MAPE_U ≤ 2%、单点 ≤ 5%、MAPE_νt ≤ 10%、|τ_w/u*² − 1| ≤ 5%；R52 现行门 U ≤ 5%（单点）并列；×0.5/×2 敏感性。"""
import sys, json, math
import numpy as np
K = 0.41; CR1 = 0.5; CV1 = 7.1
import re
P, M, out = sys.argv[1:4]; p = json.load(open(P)); m = json.load(open(M))
z0, us, nu, hs, D = m['z0'], m['u_star'], m['nu'], m['hs'], m['Delta']
def target(z):
    U = us / K * np.log((z + z0) / z0); nt = K * us * (z + z0); d = z + 0.03 * hs
    chi = nt / nu + CR1 * hs / d; fv1 = chi ** 3 / (chi ** 3 + CV1 ** 3); return U, nt * fv1, nt
conv = re.findall(r'Minimal residual ([0-9.eE+-]+) satisfied', open(sys.argv[4]).read())
r = {'converged_1e-8': conv, 'time': p['time'], 'grade': m['grade'], 'config': m['config'], 'stations': {}}
TH = {'MAPE_U': 0.02, 'max_U': 0.05, 'MAPE_nut': 0.10, 'tau': 0.05}
for st in ('x0', 'x130'):
    s = p[st]; z = np.array(s['z']); sel = z <= 48.0 + 1e-9
    z = z[sel]; U = np.array(s['Ux'])[sel]; nut = np.array(s['nut'])[sel]
    Ut, nutt, ntt = target(z)
    eU = np.abs(U - Ut) / Ut; en = np.abs(nut - nutt) / nutt
    r['stations'][st] = {'x': s['x'], 'y': s['y'], 'n_pts': int(sel.sum()), 'z_first': float(z[0]),
        'MAPE_U': float(eU.mean()), 'max_U': float(eU.max()), 'z_at_max_U': float(z[np.argmax(eU)]),
        'MAPE_nut': float(en.mean()), 'max_nut': float(en.max()), 'z_at_max_nut': float(z[np.argmax(en)]),
        'signed_mean_U': float(((U - Ut) / Ut).mean()), 'signed_mean_nut': float(((nut - nutt) / nutt).mean())}
# τ_w：方案 §3.2「楼位处」= x0 列首层；ν_t,w 只有全地面平均/min/max，三者都报，判定取平均。x130 只报
r['tau_w'] = {}
for st in ('x0', 'x130'):
    U1 = p[st]['Ux'][0]; assert abs(p[st]['z'][0] - D) < 1e-6
    r['tau_w'][st] = {k: (nu + n) * U1 / D / us ** 2 - 1 for k, n in zip(('mean', 'min', 'max'), (p['nut_ground'], *p['nut_ground_min_max']))}
r['tau_w']['ratio_minus_1'] = r['tau_w']['x0']['mean']
for st in ('x0', 'x130'):
    z = np.array(p[st]['z']); s = (z <= 48) & (z > z[0]); Ut = target(z)[0]; r['stations'][st]['max_U_excl_first(report only)'] = float((np.abs(np.array(p[st]['Ux']) - Ut) / Ut)[s].max())
r['drift_max|U130/U0-1|'] = float(np.abs(np.array(p['x130']['Ux']) / np.array(p['x0']['Ux']) - 1)[np.array(p['x0']['z']) <= 48].max())
def judge(f):
    ok = {}
    for st in ('x0', 'x130'):
        q = r['stations'][st]
        ok[st] = {'MAPE_U': q['MAPE_U'] <= TH['MAPE_U'] * f, 'max_U': q['max_U'] <= TH['max_U'] * f, 'MAPE_nut': q['MAPE_nut'] <= TH['MAPE_nut'] * f}
    ok['tau'] = abs(r['tau_w']['ratio_minus_1']) <= TH['tau'] * f
    ok['all'] = all(all(v.values()) for k, v in ok.items() if isinstance(v, dict)) and ok['tau']
    return ok
r['pass'] = judge(1.0); r['sensitivity'] = {'x0.5': judge(0.5), 'x2': judge(2.0)}
r['R52_gate_U_point<=5%'] = {st: r['stations'][st]['max_U'] <= 0.05 for st in ('x0', 'x130')}
json.dump(r, open(out, 'w'), indent=1); print(json.dumps(r, indent=1))
