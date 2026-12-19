#!/usr/bin/env python3
"""N11 ⑤：v1 gateB_two.py 的再附长度算法（crossing + centerline，原样 import，不改）用人造 τx 场检验。
人造场：地面面元中心在 x∈[8,40]、y∈{±Δ/2,±3Δ/2,…}，τx 解析给定；应得再附点已知。"""
import sys, json, importlib.util, numpy as np
spec = importlib.util.spec_from_file_location('gb', sys.argv[1]); gb = importlib.util.module_from_spec(spec)
src = open(sys.argv[1]).read(); head = src.split('def grade')[0].replace('r21_in, dm, df, out = sys.argv[1:5]; r21 = float(r21_in)', '')  # 只取函数定义；去掉读命令行参数那一行，其余不改
exec(compile(head, 'gateB_two_head', 'exec'), gb.__dict__)
res = []
def grid(dx):
    x = np.arange(8 + dx / 2, 40, dx); y = np.array([-1.5, -0.5, 0.5, 1.5]) * dx
    X, Y = np.meshgrid(x, y); return np.c_[X.ravel(), Y.ravel(), np.zeros(X.size)]
def run(name, tauf, s0, expect, dx=0.05, tol=None):
    C = grid(dx); tx = tauf(C[:, 0]); tau = np.c_[tx, 0 * tx, 0 * tx]
    x, t = gb.centerline(C, tau); st, xr = gb.crossing(x, t, s0, 8.0)
    tol = tol if tol is not None else dx
    ok = (expect is None and xr is None) or (expect is not None and xr is not None and abs(xr - expect) <= tol)
    res.append({'case': name, 's0': s0, 'state': st, 'x_found': xr, 'x_expect': expect, 'pass': bool(ok)})
xr = 14.0
for s0 in (+1, -1):
    run('单一回流区 tanh', lambda x: s0 * np.tanh((x - xr) / 0.8), s0, xr)
    run('角部涡：x<8.3 正向，之后回流到 14', lambda x: s0 * np.where(x < 8.3, 0.2, np.tanh((x - xr) / 0.8)), s0, xr)
    run('回流区内有一小段噪声正向 (8.9–9.0)', lambda x: s0 * np.where((x > 8.9) & (x < 9.0), 0.01, np.tanh((x - xr) / 0.8)), s0, xr)
    run('无回流', lambda x: s0 * (0.5 + 0 * x), s0, None)
    run('回流不再附', lambda x: -s0 * (0.5 + 0 * x), s0, None)
for dx in (0.1, 0.05, 0.025):
    run(f'线性插值精度 dx={dx}', lambda x: np.sin((x - xr) / 3.0), +1, xr, dx=dx, tol=1e-3 * dx)
print(json.dumps(res, ensure_ascii=False, indent=1))
print('PASS', sum(r['pass'] for r in res), '/', len(res))
