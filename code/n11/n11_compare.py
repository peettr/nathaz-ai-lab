#!/usr/bin/env python3
"""R50.2 S0-b N11：把 DAFoam 输出与 Python 参考端逐单元对照，写 JSON。
用法：
  n11_compare.py algebra <case> <time>        DAFoam 诊断场（*R50）对 ref_impl2（输入取同一时刻 DAFoam 写出的 gradUR50、DSDtR50、nuTilda、nuR50、yWallR50、betaFIR50）
  n11_compare.py manuf <case> <kind> <margin> 制造场：gradU、DSDt 对解析值（距边界 ≥margin 层的单元），ξ1、r̃ 符号
  n11_compare.py reg <case> <time>            polyTanh：特征与 betaFINuTilda 对参考
  n11_compare.py bitwise <caseA> <caseB> <time> 两个算例的场文件与残差日志逐字比较
阈值（N11 计划 §2，假设）：代数量相对差 ≤1e-10；极限情形逐位一致。"""
import json, re, sys, pathlib, math
import numpy as np
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from ref_impl2 import sa_fields, sa_consts, rb_consts, fr1_guarded, fd_guarded, beta_eff, poly_tanh, xi_features
from ref_impl import SW, mag2

def read_field(path):
    t = pathlib.Path(path).read_text()
    i = t.index('internalField'); seg = t[i:]
    m = re.match(r'internalField\s+uniform\s+([^;]+);', seg)
    if m:
        v = m.group(1).strip().strip('()').split(); return ('uniform', np.array([float(x) for x in v]))
    m = re.match(r'internalField\s+nonuniform\s+List<(\w+)>\s*(\d+)\s*\(', seg)
    assert m, path
    typ, n = m.group(1), int(m.group(2)); body = seg[m.end():]
    if typ == 'scalar':
        a = np.array(body.split(')', 1)[0].split(), dtype=float)
    else:
        rows = re.findall(r'\(([^()]*)\)', body.split('\n)', 1)[0]); a = np.array([[float(x) for x in r.split()] for r in rows])
    assert len(a) == n, (path, len(a), n); return (typ, a)

def F(case, time, name, n=None):
    typ, a = read_field(pathlib.Path(case) / str(time) / name)
    if typ == 'uniform':
        assert n is not None; a = np.tile(a, (n, 1)) if a.size > 1 else np.full(n, a[0])
    return a

def tensor(a):  # OpenFOAM tensor xx xy xz yx yy yz zx zy zz -> G[i,j]
    return a.reshape(-1, 3, 3)

def symm(a):  # xx xy xz yy yz zz
    S = np.zeros((len(a), 3, 3)); idx = [(0, 0), (0, 1), (0, 2), (1, 1), (1, 2), (2, 2)]
    for k, (i, j) in enumerate(idx): S[:, i, j] = a[:, k]; S[:, j, i] = a[:, k]
    return S

def rel(a, b):
    a = np.asarray(a, float); b = np.asarray(b, float)
    floor = 1e-12 * max(np.max(np.abs(b)), 1e-300)
    d = np.abs(a - b) / np.maximum(np.abs(b), floor)
    return float(np.max(d)), int(np.argmax(d))

def algebra(case, time):
    case = pathlib.Path(case); cfg = json.loads((case / 'n11_cfg.json').read_text()); co = cfg.get('coeffs', {})
    G = tensor(F(case, time, 'gradUR50')); n = len(G)
    DSDt = symm(F(case, time, 'DSDtR50', n)); nuT = F(case, time, 'nuTildaR50', n); nu = F(case, time, 'nuR50', n)
    y0 = F(case, time, 'yWallR50', n); bFI = F(case, time, 'betaFIR50', n)
    ks = float(co.get('ks', 0.0)); rbm = int(co.get('useRB', 0))
    if rbm:
        sig = float(co.get('sigmaNut', 0.66666)); c = rb_consts(sigma=sig, cb1=float(co.get('Cb1', 0.1355)))
        rb = dict(Cs1=float(co.get('Cs1', 0.25)), Cs2=float(co.get('Cs2', 0.65)), Cw0=float(co.get('Cw0', 0.4)))
    else:
        c = sa_consts(); rb = None
    sa = sa_fields(G, nuT, nu, y0, ks=ks, rb=rb, c=c)
    if int(co.get('useRC', 0)):
        fr1, rs, rt = fr1_guarded(G, DSDt, float(co.get('Cr1', 1.0)), float(co.get('Cr2', 12.0)), float(co.get('Cr3', 1.0)), clip=bool(int(co.get('rcClip', 0))))
    else:
        fr1 = np.ones(n); rs = rt = None
    nut = sa['nut']; fd = fd_guarded(nut, nu, sa['y'], G)
    be = beta_eff(co.get('betaMode', 'plain'), bFI, fd, clip=bool(int(co.get('clipBeta', 1))))
    P = c['cb1'] * sa['Stilda'] * nuT * fr1; D = c['cw1'] * sa['fw'] * (nuT / sa['y']) ** 2
    pairs = {'chiFv1R50': sa['chiF'], 'fv1R50': sa['fv1'], 'fv2R50': sa['fv2'], 'StildaR50': sa['Stilda'], 'rR50': sa['r'],
             'fwR50': sa['fw'], 'fr1R50': fr1, 'fdR50': fd, 'betaEffR50': be, 'PR50': P, 'DR50': D, 'yR50': sa['y'], 'nutR50': nut}
    if rs is not None: pairs.update({'rstarR50': rs, 'rtildeR50': rt})
    out = {}
    for k, ref in pairs.items():
        d, i = rel(F(case, time, k, n), ref); out[k] = {'max_rel': d, 'cell': i, 'pass': d <= 1e-10}
    out['_ranges'] = {'chi': [float(np.min(nuT / nu)), float(np.max(nuT / nu))], 'r': [float(sa['r'].min()), float(sa['r'].max())],
                      'fr1': [float(fr1.min()), float(fr1.max())], 'fd': [float(fd.min()), float(fd.max())], 'beta': [float(be.min()), float(be.max())]}
    return out

def interior(C, margin, case):
    info = json.loads((pathlib.Path(case) / 'n11_case.json').read_text()); N = info['N']
    h = 1.0 / N; x, y = C[:, 0], C[:, 1]
    return (x > 0.5 + margin * h) & (x < 1.5 - margin * h) & (y > -0.5 + margin * h) & (y < 0.5 - margin * h)

def exact(kind, C):
    import sympy as sp
    x, y = sp.symbols('x y', real=True); r = sp.sqrt(x ** 2 + y ** 2)
    if kind == 'shear': U = [2 * y, 0]
    elif kind == 'strain': U = [x / 2, -y / 2]
    elif kind == 'rot': U = [-sp.Rational(3, 2) * y, sp.Rational(3, 2) * x]
    else:
        nn = {'vortex05': sp.Rational(1, 2), 'vortexm15': -sp.Rational(3, 2)}[kind]; U = [-r ** nn * y / r, r ** nn * x / r]
    A = [[sp.diff(U[i], v) for v in (x, y)] for i in range(2)]
    S = [[(A[i][j] + A[j][i]) / 2 for j in range(2)] for i in range(2)]
    DS = [[U[0] * sp.diff(S[i][j], x) + U[1] * sp.diff(S[i][j], y) for j in range(2)] for i in range(2)]
    fA = sp.lambdify((x, y), A, 'numpy'); fD = sp.lambdify((x, y), DS, 'numpy')
    n = len(C); Am = np.zeros((n, 3, 3)); Dm = np.zeros((n, 3, 3))
    a = np.array(fA(C[:, 0], C[:, 1]), dtype=object); d = np.array(fD(C[:, 0], C[:, 1]), dtype=object)
    for i in range(2):
        for j in range(2):
            Am[:, i, j] = np.broadcast_to(np.asarray(a[i][j], float), n); Dm[:, i, j] = np.broadcast_to(np.asarray(d[i][j], float), n)
    return np.swapaxes(Am, 1, 2), Dm   # G = Aᵀ (OpenFOAM convention)

def manuf(case, kind, margin):
    case = pathlib.Path(case); C = F(case, 'constant', 'C') if False else None
    typ, C = read_field(case / 'C'); m = interior(C, int(margin), case)
    G = tensor(F(case, 0, 'gradUR50')); n = len(G); DSDt = symm(F(case, 0, 'DSDtR50', n))
    Ge, De = exact(kind, C)
    U0 = F(case, 0, 'UR50', n); Ug = F(case, 0, 'U', n)
    u_init_maxdiff = float(np.max(np.abs(U0 - Ug)))
    scaleG = np.max(np.abs(Ge[m])) or 1.0; scaleD = max(np.max(np.abs(De[m])), 1e-300)
    eG = float(np.max(np.abs(G[m] - Ge[m])) / scaleG); eD = float(np.max(np.abs(DSDt[m] - De[m])) / (scaleD if scaleD > 1e-200 else 1.0))
    out = {'kind': kind, 'UR50_vs_initial_U_maxabs': u_init_maxdiff, 'n_interior': int(m.sum()), 'gradU_maxerr_rel': eG, 'DSDt_maxerr_rel_or_abs': eD}
    VoSx1, _, _ = xi_features(G, np.ones(n), np.ones(n), np.zeros(n))
    out['xi1_interior'] = [float(VoSx1[m].min()), float(VoSx1[m].max())]
    f, rs, rt = fr1_guarded(G, DSDt); fe, rse, rte = fr1_guarded(Ge, De)
    fd_ = F(case, 0, 'fr1R50', n) if (case / '0' / 'fr1R50').exists() else None
    out['rtilde_exact_range'] = [float(rte[m].min()), float(rte[m].max())]
    out['rtilde_dafoam_range'] = [float(rt[m].min()), float(rt[m].max())]
    out['rtilde_sign_agree'] = bool(np.all(np.sign(rt[m]) == np.sign(rte[m]))) if np.max(np.abs(rte[m])) > 1e-12 else None
    out['fr1_exact_range'] = [float(fe[m].min()), float(fe[m].max())]
    if fd_ is not None:
        out['fr1_dafoam_range'] = [float(fd_[m].min()), float(fd_[m].max())]
        out['fr1_maxabs_err_vs_exact'] = float(np.max(np.abs(fd_[m] - fe[m])))
    return out

def reg(case, time):
    case = pathlib.Path(case); cfg = json.loads((case / 'n11_cfg.json').read_text()); co = cfg.get('coeffs', {})
    f1 = F(case, time, 'VoS'); n = len(f1); f2 = F(case, time, 'PoD', n); f3 = F(case, time, 'tanhRSA', n); g = F(case, time, 'betaFINuTilda', n)
    out = {'g_vs_polyTanh': rel(g, np.clip(poly_tanh(cfg['theta'], [f1, f2, f3]), -1, 1))[0]}
    G = tensor(F(case, time, 'gradUR50', n)); DSDt = symm(F(case, time, 'DSDtR50', n)); nuT = F(case, time, 'nuTildaR50', n)
    nu = F(case, time, 'nuR50', n); y0 = F(case, time, 'yWallR50', n); ks = float(co.get('ks', 0.0))
    sa = sa_fields(G, nuT, nu, y0, ks=ks); c = sa_consts()
    fr1 = fr1_guarded(G, DSDt)[0] if int(co.get('useRC', 0)) else np.ones(n)
    P = c['cb1'] * sa['Stilda'] * nuT * fr1; D = c['cw1'] * sa['fw'] * (nuT / sa['y']) ** 2
    x1, x2, x3 = xi_features(G, P, D, sa['r'])
    out.update({'xi1_vs_ref': rel(f1, x1)[0], 'xi2_vs_ref': rel(f2, x2)[0], 'xi3_vs_ref': rel(f3, x3)[0]})
    out['pass'] = all(v <= 1e-10 for k, v in out.items() if k != 'pass')
    return out

def bitwise(a, b, time):
    a, b = pathlib.Path(a), pathlib.Path(b); out = {}
    for f in ('U', 'p', 'nuTilda', 'nut', 'phi'):
        ta = (a / str(time) / f).read_text(); tb = (b / str(time) / f).read_text()
        ia, ib = ta.index('internalField'), tb.index('internalField')
        out[f] = ta[ia:] == tb[ib:]
    la = re.findall(r'Solving for .*', (a / 'log.n11').read_text()); lb = re.findall(r'Solving for .*', (b / 'log.n11').read_text())
    out['residual_lines'] = len(la); out['residual_log_identical'] = la == lb
    out['pass'] = all(out[f] for f in ('U', 'p', 'nuTilda', 'nut', 'phi')) and out['residual_log_identical'] and len(la) > 0
    return out

def latest(case):
    ts = [d.name for d in pathlib.Path(case).iterdir() if d.is_dir() and re.fullmatch(r'[0-9.eE+-]+', d.name) and d.name != '0']
    return max(ts, key=float)

def fieldsdiff(a, b):
    ta, tb = latest(a), latest(b); out = {'time_a': ta, 'time_b': tb}
    for f in ('U', 'p', 'nuTilda'):
        A = F(a, ta, f); Bf = F(b, tb, f, len(A))
        sc = np.max(np.abs(Bf)); out[f] = float(np.max(np.abs(A - Bf)) / (sc if sc > 0 else 1.0))
    return out

def loglaw(case, ks, kappa=0.41):
    """全粗糙对数律：出口前 x∈[30,35] 的下半通道剖面，u_τ 由近壁两点的 ν_eff dU/dy 外推不可靠，改用 τ_w = 从 log.n11 的 wallShearStress 不可得，
    这里用剖面拟合：在 y∈[0.05,0.2]（距下壁）上拟合 U = (u_τ/κ) ln(y/ks) + u_τ B，报 B（应 ≈8.5，Aupoix & Spalart 2003 式 7）与拟合残差。"""
    t = latest(case); typ, C = read_field(pathlib.Path(case) / 'C'); U = F(case, t, 'U', len(C))
    x, y = C[:, 0], C[:, 1]; m = (x > 30) & (x < 35) & (y > 0.05) & (y < 0.2)
    xs = np.log(y[m] / ks); A = np.c_[xs / kappa, np.ones(m.sum())]
    coef, *_ = np.linalg.lstsq(A, U[m, 0], rcond=None); utau, c0 = coef; B = c0 / utau
    res = U[m, 0] - A @ coef
    return {'time': t, 'n_points': int(m.sum()), 'u_tau_fit': float(utau), 'B_fit': float(B), 'fit_rms_rel': float(np.sqrt(np.mean(res ** 2)) / np.mean(U[m, 0])),
            'hs_plus': float(utau * ks / json.loads((pathlib.Path(case) / 'n11_case.json').read_text())['nu'])}

def loglawp(case, ks, kappa=0.41, h=0.5):
    """周期槽道：u_τ 两种取法——(1) 动量平衡 τ_w = (dp/dx)·h，dp/dx 取 meanVelocityForce 日志里最后一个非零 pressure gradient；
    (2) 壁面离散剪切 (ν+ν_t,w)·U1/y1。B = U/u_τ − (1/κ) ln(y/k_s)，y ∈ [0.02, 0.2]（ks = 0 时报光滑壁 B = U⁺ − (1/κ) ln y⁺）。"""
    t = latest(case); typ, C = read_field(pathlib.Path(case) / 'C'); n = len(C); U = F(case, t, 'U', n)
    nu = json.loads((pathlib.Path(case) / 'n11_case.json').read_text())['nu']
    log = (pathlib.Path(case) / 'log.n11').read_text()
    gp = [float(v) for v in re.findall(r'pressure gradient = ([0-9.eE+-]+)', log) if abs(float(v)) > 1e-8]
    conv = re.findall(r'Minimal residual ([0-9.eE+-]+)', log)
    txt = (pathlib.Path(case) / t / 'nut').read_text(); seg = txt[txt.index('bottom'):txt.index('top')]
    m = re.search(r'value\s+(?:uniform\s+([0-9.eE+-]+)|nonuniform List<scalar>\s*\d+\s*\(([^)]*)\))', seg)
    nutw = float(m.group(1)) if m.group(1) else float(np.mean(np.array(m.group(2).split(), float)))
    y = C[:, 1]; ys = np.unique(np.round(y, 10)); prof = np.array([(yy, U[np.abs(y - yy) < 1e-9, 0].mean()) for yy in ys]); prof = prof[prof[:, 0] < 0.5]
    y1, U1 = prof[0]
    out = {'time': t, 'converged_res': conv[:1], 'N_half_cells': int(len(prof)), 'y1': float(y1), 'nut_wall': nutw, 'dpdx': gp[-1] if gp else None}
    for name, ut in (('mom', math.sqrt(gp[-1] * h) if gp else None), ('wall', math.sqrt((nu + nutw) * U1 / y1))):
        if ut is None: continue
        sel = (prof[:, 0] >= 0.02) & (prof[:, 0] <= 0.2)
        if ks > 0: B = prof[sel, 1] / ut - np.log(prof[sel, 0] / ks) / kappa
        else: B = prof[sel, 1] / ut - np.log(prof[sel, 0] * ut / nu) / kappa
        out[name] = {'u_tau': ut, 'hs_plus': ut * ks / nu, 'y1_plus': ut * y1 / nu, 'B_mean': float(B.mean()), 'B_min': float(B.min()), 'B_max': float(B.max())}
    return out

if __name__ == '__main__':
    cmd = sys.argv[1]
    res = {'algebra': lambda: algebra(sys.argv[2], sys.argv[3]), 'manuf': lambda: manuf(sys.argv[2], sys.argv[3], sys.argv[4]),
           'reg': lambda: reg(sys.argv[2], sys.argv[3]), 'bitwise': lambda: bitwise(sys.argv[2], sys.argv[3], sys.argv[4]),
           'fieldsdiff': lambda: fieldsdiff(sys.argv[2], sys.argv[3]), 'loglaw': lambda: loglaw(sys.argv[2], float(sys.argv[3])), 'loglawp': lambda: loglawp(sys.argv[2], float(sys.argv[3]))}[cmd]()
    print(json.dumps({'test': cmd, 'args': sys.argv[2:], 'result': res}))
