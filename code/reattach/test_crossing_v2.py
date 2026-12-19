#!/usr/bin/env python3
import json, numpy as np, sys
sys.path.insert(0, '.'); from crossing_v2 import crossing_v2
res = []; xr = 14.0
def grid(dx): return np.arange(8 + dx / 2, 40, dx)
def run(name, f, s0, expect, dx=0.05, lmin=0.5, tol=None):
    x = grid(dx); st, xc = crossing_v2(x, f(x), s0, 8.0, lmin); tol = dx if tol is None else tol
    ok = (expect == 'near_end' and st == 'reattach_near_end') or (expect is None and xc is None) or (expect is not None and xc is not None and expect != 'near_end' and abs(xc - expect) <= tol)
    res.append({'case': name, 's0': s0, 'lmin': lmin, 'state': st, 'x_found': xc, 'x_expect': expect, 'pass': bool(ok)})
for s0 in (+1, -1):
    run('单一回流区 tanh', lambda x: s0 * np.tanh((x - xr) / 0.8), s0, xr)
    run('角部涡 x<8.3 正向', lambda x: s0 * np.where(x < 8.3, 0.2, np.tanh((x - xr) / 0.8)), s0, xr)
    run('回流区内短段噪声正向 0.1 长', lambda x: s0 * np.where((x > 8.9) & (x < 9.0), 0.01, np.tanh((x - xr) / 0.8)), s0, xr)
    run('二次泡：14 再附、20–21 再回流', lambda x: s0 * np.where((x > 20) & (x < 21), -0.1, np.tanh((x - xr) / 0.8)), s0, xr)
    run('无回流', lambda x: s0 * (0.5 + 0 * x), s0, None)
    run('回流不再附', lambda x: -s0 * (0.5 + 0 * x), s0, None)
    run('末端前 0.2 才转正向（不足 lmin）', lambda x: s0 * np.where(x < 39.8, -0.5, 0.5), s0, 'near_end', lmin=0.5)
    run('回流区内正向段 0.3 长、lmin=0.5 应滤掉', lambda x: s0 * np.where((x > 10) & (x < 10.3), 0.05, np.tanh((x - xr) / 0.8)), s0, xr, lmin=0.5)
for dx in (0.1, 0.05, 0.025):
    run(f'线性插值精度 dx={dx}', lambda x: np.sin((x - xr) / 3.0), +1, xr, dx=dx, tol=1e-3 * dx)
print(json.dumps(res, ensure_ascii=False, indent=1)); print('PASS', sum(r['pass'] for r in res), '/', len(res))
