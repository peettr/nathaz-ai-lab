#!/usr/bin/env python3
"""R50.2 v2 · N11 参考实现第 2 部分（11-29 写；独立于 DAFoam C++，逐单元）。
在 ref_impl.py（xi1、f_d、f_r1 的张量部分，sha 记在 RESULT_N11_ref_20261129.md）之上补：
SA 标准函数、粗糙壁 Boeing 扩展、橡皮筋 SA（按作者代码逻辑重写，非拷贝 C++）、β 映射、P、D、ξ2、ξ3。
输入约定同 ref_impl：G = OpenFOAM fvc::grad(U)，G[i,j] = ∂u_j/∂x_i。
公式出处：
- SA：DAFoam DASpalartAllmaras.C（v5.1.1）第 124–171 行（本线 src_ref/ 副本），与 Spalart & Allmaras 1992 的标准 SA（无 ft2）。
- 粗糙壁：Aupoix & Spalart 2003，IJHFF 24，p.456 式 (6)(10)(11)(12)：d = d_min + 0.03 h_s；fv1 里 χ = ν̃/ν + c_R1 h_s/d，c_R1 = 0.5；
  fv2 = 1 − (ν̃/ν)/(1 + (ν̃/ν) fv1)（式 12 用 ν̃/(ν+ν̃ fv1)，与此等价）。
- 橡皮筋：Bin 等 arXiv 2310.09368 v1 式 (6)(10)(11)(12)；r<1 段的 F0、F1、F2 多项式与 r<Cw0 的线性段取自作者代码
  （github yuanweibin/Rubber-Band-Spalart-Allmaras，commit 0d1b413c，SpalartAllmarasRubberBand.C 第 103–216 行）。
- SA-RC：Shur 等 2000，AIAA J 38(5) p.785（c_r1 = 1.0、c_r2 = 12、c_r3 = 1.0；原文无 f_r1 限幅）。
  守护：r* = (|S|+s0)/(|Ω|+s0)，s0 = 1e-30（S = Ω = 0 时 r* = 1）；r̃ 分母 D⁴ + 1e-120。与 C++ 相同，避免 0/0。
- 屏蔽：DDES f_d = 1 − tanh[(8 r_d)³]（Spalart 等 2006，卡待 lit），r_d 上限 10、|∇U| 下限 1e-30（与 C++ 相同的数值守护）。
"""
import numpy as np
from ref_impl import SW, mag2

KAPPA = 0.41

def sa_consts(sigma=0.66666, kappa=KAPPA, cb1=0.1355, cb2=0.622, cw2=0.3, cw3=2.0, cv1=7.1, cs=0.3):
    return dict(sigma=sigma, kappa=kappa, cb1=cb1, cb2=cb2, cw1=cb1 / kappa ** 2 + (1 + cb2) / sigma,
                cw2=cw2, cw3=cw3, cv1=cv1, cs=cs)

def omega_sa(G):
    """SA 的 Ω = √2 |skew(G)|，OpenFOAM mag(T) = √(T:T)。"""
    K = 0.5 * (G - np.swapaxes(G, -1, -2))
    return np.sqrt(2.0) * np.sqrt(np.einsum('...ij,...ij->...', K, K))

def sa_fields(G, nuT, nu, y0, ks=0.0, cR1=0.5, rb=None, c=None):
    """返回 dict：chiF、fv1、fv2、Stilda、r、fw、nut、y。rb=None 为标准 SA；rb=dict(Cs1,Cs2,Cw0) 为橡皮筋。
    rb 模式下 c 里的 cb2 必须已按 2.433σ−1 设好（由调用方保证，见 rb_consts）。"""
    c = c or sa_consts()
    y = y0 + 0.03 * ks
    chi = nuT / nu
    chiF = chi + cR1 * ks / y if ks > 0 else chi.copy()
    if rb is None:
        fv1 = chiF ** 3 / (chiF ** 3 + c['cv1'] ** 3)
    else:
        fv1 = (1.0 - np.exp(-chiF / c['kappa'] / 17.0)) ** 2
    fv2 = 1.0 - chi / (1.0 + chi * fv1)
    Om = omega_sa(G)
    St0 = Om + fv2 * nuT / (c['kappa'] * y) ** 2
    if rb is None:
        St = np.maximum(St0, c['cs'] * Om)
        r = np.minimum(nuT / (np.maximum(St, 1e-15) * (c['kappa'] * y) ** 2), 10.0)
    else:
        St = St0
        r = np.maximum(np.minimum(nuT / (np.maximum(St, 1e-10) * (c['kappa'] * y) ** 2), 1000.0), 1e-10)
    g = r + c['cw2'] * (r ** 6 - r)
    if rb is None:
        fw = g * ((1 + c['cw3'] ** 6) / (g ** 6 + c['cw3'] ** 6)) ** (1.0 / 6.0)
    else:
        fw = fw_rb(r, g, c, rb)
    return dict(chiF=chiF, fv1=fv1, fv2=fv2, Stilda=St, r=r, fw=fw, nut=nuT * fv1, y=y)

def rb_consts(sigma=2.0 / 3.0, cb1=0.1355, kappa=KAPPA):
    """橡皮筋：c_b2 = 2.433σ − 1（Bin 式 10），c_w1 按式 2 重算。"""
    return sa_consts(sigma=sigma, kappa=kappa, cb1=cb1, cb2=2.433 * sigma - 1.0)

def fw_rb(r, g, c, rb):
    C1 = c['cb1'] / c['kappa'] ** 2 / c['cw1']; C2 = 1.0 / c['sigma'] / c['cw1']; C3 = (1.0 + c['cb2']) / c['sigma'] / c['cw1']
    X = rb['Cw0']
    F = lambda x: (0.540 * x - 0.130 * x * x, -0.213 + 0.623 * x, 0.049 - 0.365 * x + 0.316 * x * x)
    F0X, F1X, F2X = F(X); FwX = C1 / X + C2 * F2X / F0X ** 2 + C3 * (F1X / F0X) ** 2
    A = 10.0 ** (2 * rb['Cs2'] - 1) - 1.0; Binv = 5.0 / 10.0 ** (4 * rb['Cs1'] - 1)
    out = g.copy()
    F0, F1, F2 = F(r)
    m1 = (r <= 1.0) & (r >= X); out[m1] = (C1 / np.maximum(r, 1e-10) + C2 * F2 / F0 ** 2 + C3 * (F1 / F0) ** 2)[m1]
    m2 = (r >= 0.0) & (r < X); out[m2] = (FwX / X * r)[m2]
    m3 = r > 1.0; out[m3] = (A * np.tanh((r - 1.0) * Binv) + 1.0)[m3]
    return out

def fr1_guarded(G, DSDt, cr1=1.0, cr2=12.0, cr3=1.0, clip=False):
    S, W = SW(G); s, w = mag2(S), mag2(W)
    rstar = (s + 1e-30) / (w + 1e-30)
    D2 = 0.5 * (s ** 2 + w ** 2)
    rt = 2.0 * np.einsum('...ik,...jk,...ij->...', W, S, DSDt) / (D2 ** 2 + 1e-120)
    f = (1 + cr1) * 2 * rstar / (1 + rstar) * (1 - cr3 * np.arctan(cr2 * rt)) - cr1
    if clip: f = np.clip(f, 0.0, 1.25)
    return f, rstar, rt

def fd_guarded(nut, nu, y, G, kappa=KAPPA, cd=8.0):
    ud = np.sqrt(np.einsum('...ij,...ij->...', G, G))
    rd = np.minimum((nut + nu) / (kappa ** 2 * y ** 2 * np.maximum(ud, 1e-30)), 10.0)
    return 1.0 - np.tanh((cd * rd) ** 3)

def beta_eff(mode, betaFI, fd=None, clip=True, bmin=0.5, bmax=2.0):
    if mode == 'plain': return betaFI.copy()
    b = 1.0 + fd * betaFI
    return np.clip(b, bmin, bmax) if clip else b

def poly_tanh(theta, feats):
    """DARegression polyTanh：tanh(θ0 + Σθ_j f_j + Σ_{j<=k} θ_jk f_j f_k)，参数顺序同 C++。"""
    n = len(feats); it = iter(theta); s = next(it) * np.ones_like(feats[0])
    for j in range(n): s = s + next(it) * feats[j]
    for j in range(n):
        for k in range(j, n): s = s + next(it) * feats[j] * feats[k]
    rest = list(it); assert not rest, 'theta 长度应为 1+n+n(n+1)/2'
    return np.tanh(s)

def xi_features(G, P, D, r):
    """ξ1 = (|S|−|Ω|)/(|S|+|Ω|) 经 DAFoam VoS 的平移缩放实现：VoS = |Ω|/(|S|+|Ω|+1e-16)，ξ1 = −2(VoS − 0.5)。
    ξ2 经 PoD = P/(P+D+1e-16)：ξ2 = 2(PoD − 0.5)。ξ3 = tanh(r)。这里按 DAFoam 的 1e-16 守护写，便于逐位对照。"""
    K = 0.5 * (G - np.swapaxes(G, -1, -2)); Sy = 0.5 * (G + np.swapaxes(G, -1, -2))
    mO = np.sqrt(np.einsum('...ij,...ij->...', K, K)); mS = np.sqrt(np.einsum('...ij,...ij->...', Sy, Sy))
    VoS = mO / (mS + mO + 1e-16); PoD = P / (D + P + 1e-16)
    return (VoS - 0.5) * -2.0, (PoD - 0.5) * 2.0, np.tanh(r)
