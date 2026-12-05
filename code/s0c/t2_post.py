#!/usr/bin/env python3
"""R50.2 S0-c T2 后处理：下壁 Cf(x) 与再附点，对 CFL3D SA（TMR）按 S0c_计划 §A 判据打分。
用法：t2_post.py <L(1|2)> <latest.tgz 解开后的目录> <tmr_dl 目录> <out.json>
- 面中心由 p2d_to_foam.build() 本地重建（与作业里转换同一脚本、同一网格文件，确定性）；
- wallShearStress 取 walls 补丁；下壁 = 面中心 y < 1 + 1e-6 且面法向竖直（排除台阶立面 x = 0）；
- Cf = s·2·τ_x（U∞ = 1），s 取使台阶前 x ∈ [−10, −1] 平均 Cf > 0 的符号；
- 再附点用 crossing_v2（lmin = 0.1H）与 v1 crossing 并报。"""
import sys, json, re, pathlib, importlib.util
import numpy as np
here = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(here)); sys.path.insert(0, str(here.parent / 'n11' / 'reattach'))
import p2d_to_foam as P
from crossing_v2 import crossing_v2

def boundary_list(path, patch):
    t = pathlib.Path(path).read_text(); s = t[t.index('boundaryField'):]; s = s[s.index(patch):]
    m = re.search(r'value\s+nonuniform\s+List<(\w+)>\s*(\d+)\s*\(', s)
    n = int(m.group(2)); body = s[m.end():]
    if m.group(1) == 'vector':
        rows = re.findall(r'\(([^()]*)\)', body)[:n]; return np.array([[float(v) for v in r.split()] for r in rows])
    return np.array(body.split(')', 1)[0].split()[:n], float)

def v1_crossing(x, tx, s0, x0):
    m = x >= x0; x = x[m]; tx = tx[m]; fwd = np.sign(tx) == s0
    if fwd.all(): return 'no_reverse', None
    i0 = int(np.argmax(~fwd))
    for i in range(i0 + 1, len(x)):
        if fwd[i] and not fwd[i - 1]: return 'reattach', float(x[i - 1] + (x[i] - x[i - 1]) * (0 - tx[i - 1]) / (tx[i] - tx[i - 1]))
    return 'no_reattach', None

def read_ref(p):
    rows = [l.split()[:2] for l in open(p) if l.strip() and l.strip()[0] in '-.0123456789']
    return np.array(rows, float)

L, d, tmr, out = sys.argv[1:5]; d = pathlib.Path(d); tmr = pathlib.Path(tmr)
P3, faces, owner, neigh, patches, nc = P.build(P.read_p2d(tmr / f'backstep5_{L}levdn.p2dfmt.gz'), P.read_nmf(tmr / f'backstep5_{L}levdn.nmf'), 0.1)
pw = [p for p in patches if p[0] == 'walls'][0]; fw = faces[pw[2]:pw[2] + pw[3]]
cen = np.array([P3[list(f)].mean(axis=0) for f in fw])
nrm = np.array([np.cross(P3[f[1]] - P3[f[0]], P3[f[3]] - P3[f[0]]) for f in fw]); nrm /= np.linalg.norm(nrm, axis=1)[:, None]
times = [x for x in d.iterdir() if x.is_dir() and re.fullmatch(r'[0-9.]+', x.name)]; T = max(times, key=lambda x: float(x.name))
wss = boundary_list(T / 'wallShearStress', 'walls'); assert len(wss) == len(fw), (len(wss), len(fw))
low = (cen[:, 1] < 1 + 1e-6) & (np.abs(nrm[:, 1]) > 0.99)
x = cen[low, 0]; o = np.argsort(x); x = x[o]; tx = wss[low, 0][o]
# TMR 定义（backstep_val.html「The Uref is the reference velocity at the center-channel near x/H=-4 ... The skin friction
# coefficient and pressure coefficient data were also both with respect to conditions near this location」）：Cf = 2 τ_w / U_ref²
Ufield = boundary_list  # placeholder to keep name; U_ref computed below from cell centres
fr = [p for p in patches if p[0] == 'front'][0]; ffr = faces[fr[2]:fr[2] + fr[3]]
cc = np.array([P3[list(f)].mean(axis=0) for f in ffr])
tU = (T / 'U').read_text(); iU = tU.index('internalField'); mU = re.search(r'List<vector>\s*(\d+)\s*\(', tU[iU:]); nU = int(mU.group(1))
Uc = np.array([[float(v) for v in r.split()] for r in re.findall(r'\(([^()]*)\)', tU[iU + mU.end():])[:nU]])
selr = np.abs(cc[:, 0] + 4) < 0.15; kk = np.argmin(np.abs(cc[selr, 1] - 5.0)); Uref = float(Uc[selr][kk, 0]); xref = cc[selr][kk, :2].tolist()
up = (x >= -10) & (x <= -1); s = 1.0 if 2 * tx[up].mean() > 0 else -1.0; cf = s * 2 * tx / Uref ** 2; cf_inlet_norm = s * 2 * tx
ref = read_ref(tmr / 'backstep_cfl3d_cf_sa.dat'); xr_ref_state, xr_ref = crossing_v2(ref[:, 0], ref[:, 1], 1.0, 0.5, 0.1)
cf_ref = np.interp(x, ref[:, 0], ref[:, 1])
st2, xr2 = crossing_v2(x, cf, 1.0, 0.5, 0.1); st1, xr1 = v1_crossing(x, cf, 1.0, 0.5)
m_up = up; m_rec = (x >= 8) & (x <= 30)
c1 = abs(xr2 - xr_ref) if xr2 is not None else None
c2 = float(np.mean(np.abs(cf[m_up] - cf_ref[m_up]) / np.abs(cf_ref[m_up])))
c3 = float(np.max(np.abs(cf[m_rec] - cf_ref[m_rec])) / np.max(np.abs(cf_ref[m_rec])))
log = (d / 'log.n11').read_text(errors='replace')
res = {k: float(v) for k, v in zip(('Ux', 'p', 'nuTilda'), [re.findall(rf'Solving for {k}, Initial residual = ([0-9.eE+-]+)', log)[-1] for k in ('Ux', 'p', 'nuTilda')])}
r = {'level': L, 'time': T.name, 'U_ref': Uref, 'U_ref_at': xref, 'cf_definition': '2 tau_w / U_ref^2 (TMR: centre channel near x/H=-4)', 'final_initial_residuals': res, 'converged_msg': re.findall(r'Minimal residual ([0-9.eE+-]+)', log)[:1],
     'n_lower_faces': int(low.sum()), 'sign': s,
     'x_r': xr2, 'x_r_state': st2, 'x_r_v1crossing': xr1, 'x_r_ref_CFL3D': xr_ref,
     'c1_abs_dxr': c1, 'c1_pass(<=0.12)': (c1 is not None and c1 <= 0.12),
     'c2_upstream_mean_rel': c2, 'c2_pass(<=0.03)': c2 <= 0.03,
     'c3_recovery_max_over_maxref': c3, 'c3_pass(<=0.05)': c3 <= 0.05,
     'sensitivity': {f: {'c1': (c1 is not None and c1 <= 0.12 * f), 'c2': c2 <= 0.03 * f, 'c3': c3 <= 0.05 * f} for f in (0.5, 2.0)},
     'cf_min': float(cf.min()), 'cf_min_ref': float(ref[(ref[:, 0] > 0) & (ref[:, 0] < 10), 1].min())}
pathlib.Path(out).write_text(json.dumps(r, indent=1)); print(json.dumps(r))
np.savetxt(pathlib.Path(out).with_suffix('.cf.dat'), np.c_[x, cf, cf_ref], header='x cf_dafoam cf_cfl3d_interp')
