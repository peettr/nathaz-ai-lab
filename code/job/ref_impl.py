#!/usr/bin/env python3
"""R50.2 v2 · N11 参考实现（独立于 DAFoam，逐单元）。约定：输入 G 为 OpenFOAM fvc::grad(U)，G[i,j] = ∂u_j/∂x_i。
数学惯例 A[i,j] = ∂u_i/∂x_j = G[j,i]。S = (A+Aᵀ)/2，W = (A−Aᵀ)/2（W_ij 为旋转率张量，数学惯例）。
|S| = √(2 S:S)，|Ω| = √(2 W:W)（与 DASpalartAllmaras.C 第 147 行 √2·|skew(grad U)| 一致：OpenFOAM mag(T) = √(T:T)）。"""
import numpy as np
def SW(G):
    A = np.swapaxes(G, -1, -2); S = 0.5 * (A + np.swapaxes(A, -1, -2)); W = 0.5 * (A - np.swapaxes(A, -1, -2)); return S, W
def mag2(T): return np.sqrt(2.0 * np.einsum('...ij,...ij->...', T, T))
def xi1(G):
    S, W = SW(G); s, w = mag2(S), mag2(W); return (s - w) / (s + w)
def f_d(nut, nu, d, G, kappa=0.41, cd=8.0):
    """DDES 屏蔽：r_d = (ν_t+ν)/(κ² d² √(U_ij U_ij))，√(U_ij U_ij) 对转置不变。"""
    ud = np.sqrt(np.einsum('...ij,...ij->...', G, G)); rd = (nut + nu) / (kappa ** 2 * d ** 2 * np.maximum(ud, 1e-300)); return 1.0 - np.tanh((cd * rd) ** 3)
def f_r1(G, DSDt, Wframe=None, cr1=1.0, cr2=12.0, cr3=1.0):
    """SA-RC（Shur 等 2000 形式，按 NASA TMR SA-RC 页）：r* = |S|/|Ω|；
    r̃ = 2 Ω_ik S_jk (DS_ij/Dt + (ε_imn S_jn + ε_jmn S_in) Ω'_m) / D⁴，D² = 0.5(|S|²+|Ω|²)；Ω_ik 取数学惯例 W（含系统旋转时另加）。
    f_r1 = (1+cr1)·2r*/(1+r*)·[1 − cr3·atan(cr2 r̃)] − cr1。cr2、cr3 取值待 Shur 2000 卡核对（TMR 页给 cr1=1、cr2=12、cr3=1，假设）。"""
    S, W = SW(G); s, w = mag2(S), mag2(W); rstar = s / np.maximum(w, 1e-300)
    D2 = 0.5 * (s ** 2 + w ** 2)
    term = DSDt.copy()
    if Wframe is not None:
        eps = np.zeros((3, 3, 3)); eps[0, 1, 2] = eps[1, 2, 0] = eps[2, 0, 1] = 1; eps[0, 2, 1] = eps[2, 1, 0] = eps[1, 0, 2] = -1
        term = term + np.einsum('imn,...jn,m->...ij', eps, S, Wframe) + np.einsum('jmn,...in,m->...ij', eps, S, Wframe)
    rt = 2.0 * np.einsum('...ik,...jk,...ij->...', W, S, term) / np.maximum(D2 ** 2, 1e-300)
    return (1 + cr1) * 2 * rstar / (1 + rstar) * (1 - cr3 * np.arctan(cr2 * rt)) - cr1, rstar, rt
