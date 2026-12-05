#!/usr/bin/env python3
"""R50.2 S0-c G0：从重构后的末时刻场抽 x0 / x130 两站 y≈0 一列（替代 g0.qsub 内联抽取）。
用法：g0_extract.py <case> <time> > profiles.json
更正：g0.qsub 内联版用 1e-9 匹配 x、y；C0 只写 12 位有效数字，x≈130 处舍入约 1e-9，细档一列只抽到 59/78 格且混格。
这里改为按最近列 ±0.25 个网格间距匹配，并断言每列格数 = nz。"""
import sys, re, json
import numpy as np
case, T = sys.argv[1:3]
def rd(p):
    t = open(p).read(); i = t.index("internalField"); s = t[i:]
    m = re.match(r"internalField\s+nonuniform\s+List<(\w+)>\s*(\d+)\s*\(", s)
    n = int(m.group(2)); b = s[m.end():]
    if m.group(1) == "scalar": return np.array(b.split(")", 1)[0].split()[:n], float)
    body = b.split("\n)", 1)[0].replace("(", " ").replace(")", " ")
    return np.array(body.split(), float).reshape(n, 3)
meta = json.load(open(f"{case}/g0_meta.json")); nz = meta["nz"]
dx = 184.0 / meta["nx"]; dy = 96.0 / meta["ny"]
C = rd(f"{case}/C0"); U = rd(f"{case}/{T}/U"); nut = rd(f"{case}/{T}/nut"); nt = rd(f"{case}/{T}/nuTilda")
x, y, z = C.T; out = {"time": T, "extract": "g0_extract.py (tol 0.25 cell)"}
for name, xs in (("x0", 0.0), ("x130", 130.0)):
    ix = x[np.argmin(np.abs(x - xs))]; iy = y[np.argmin(np.abs(y))]
    m = (np.abs(x - ix) < 0.25 * dx) & (np.abs(y - iy) < 0.25 * dy); o = np.argsort(z[m])
    assert m.sum() == nz, (name, int(m.sum()), nz)
    out[name] = {"x": float(ix), "y": float(iy), "z": z[m][o].tolist(), "Ux": U[m, 0][o].tolist(), "nut": nut[m][o].tolist(), "nuTilda": nt[m][o].tolist()}
t = open(f"{case}/{T}/nut").read(); s = t[t.index("ground"):]
mm = re.search(r"value\s+(?:uniform\s+([0-9.eE+-]+)|nonuniform List<scalar>\s*\d+\s*\(([^)]*)\))", s)
gv = np.array([float(mm.group(1))]) if mm.group(1) else np.array(mm.group(2).split(), float)
out["nut_ground"] = float(gv.mean()); out["nut_ground_min_max"] = [float(gv.min()), float(gv.max())]
print(json.dumps(out))
