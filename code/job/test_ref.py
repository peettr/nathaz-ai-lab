#!/usr/bin/env python3
"""N11 ① 解析检验与 ② 约定核对（参考实现自测；判据：代数量相对差 ≤1e-10，C4 假设）。"""
import sys, os, json, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from ref_impl import *
res = []; ok = True
def chk(name, got, want, tol=1e-10):
    global ok
    e = float(np.max(np.abs(np.asarray(got) - want) / np.maximum(np.abs(want), 1.0))); p = e <= tol; ok &= p
    res.append({'test': name, 'got': float(np.ravel(got)[0]), 'want': float(want), 'err': e, 'pass': p})
def Gof(A): return np.swapaxes(np.asarray(A, float), -1, -2)   # 由数学惯例 A[i,j]=∂u_i/∂x_j 构造 OpenFOAM 的 G
g = 3.7; a = 2.1; om = 1.3; z0 = np.zeros((3, 3))
A_shear = z0.copy(); A_shear[0, 1] = g                      # u=(γy,0,0)：∂u/∂y=γ
A_strain = np.diag([a, -a, 0.0])                          # u=(ax,−ay,0)
A_rot = z0.copy(); A_rot[0, 1] = -om; A_rot[1, 0] = om    # u=(−ωy,ωx,0)
chk('纯剪切 ξ1', xi1(Gof(A_shear)), 0.0)
chk('纯应变 ξ1', xi1(Gof(A_strain)), 1.0)
chk('刚体旋转 ξ1', xi1(Gof(A_rot)), -1.0)
S, W = SW(Gof(A_shear)); chk('纯剪切 |S|', mag2(S), g); chk('纯剪切 |Ω|', mag2(W), g)
S, W = SW(Gof(A_rot)); chk('刚体旋转 |Ω|', mag2(W), 2 * om)
# ② 转置约定：同一速度场，OpenFOAM G 与数学 A 的 W 相差一个符号；用 G 直接当 A 时 W 变号
W_right = SW(Gof(A_rot))[1][0, 1]; W_wrong = 0.5 * (A_rot.T - A_rot)[0, 1]
chk('约定：W_xy = ½(∂u/∂y − ∂v/∂x) = −ω', W_right, -om); chk('约定：误把 G 当 A 时 W_xy 变号', W_wrong, om)
# SA-RC：纯剪切、定常（DS/Dt=0）、无系统旋转 → r*=1、r̃=0 → f_r1=1
fr, rs, rt = f_r1(Gof(A_shear), np.zeros((3, 3))); chk('纯剪切 r*', rs, 1.0); chk('纯剪切 r̃', rt, 0.0, 1e-12); chk('纯剪切 f_r1', fr, 1.0)
fr, rs, rt = f_r1(Gof(A_rot), np.zeros((3, 3))); chk('刚体旋转 f_r1 = −c_r1', fr, -1.0)
# 系统旋转下的剪切：r̃ 随系统旋转方向变号（RC 的核心）
_, _, rp = f_r1(Gof(A_shear), np.zeros((3, 3)), Wframe=np.array([0, 0, 0.5])); _, _, rm = f_r1(Gof(A_shear), np.zeros((3, 3)), Wframe=np.array([0, 0, -0.5]))
chk('系统旋转 r̃(+Ω) = −r̃(−Ω)', rp, -rm, 1e-12); res.append({'test': '系统旋转 r̃(+Ω) 数值（只报）', 'got': float(rp), 'want': None, 'err': None, 'pass': True})
# 对数层：ν_t=κu_τd，dU/dy=u_τ/(κd)，ν≪ν_t → r_d≈1 → f_d≈0
ut, d, nu = 0.3, 0.05, 1.5e-5; Al = z0.copy(); Al[0, 1] = ut / (0.41 * d)
chk('对数层 f_d≈0', f_d(0.41 * ut * d, 0.0, d, Gof(Al)), 0.0, 1e-12)
chk('远离壁面 f_d→1（r_d≪1）', f_d(1e-6, nu, 10.0, Gof(Al)), 1.0, 1e-9)
json.dump({'pass': bool(ok), 'results': res}, open(sys.argv[1] if len(sys.argv) > 1 else 'test_ref.json', 'w'), ensure_ascii=False, indent=1)
for r in res: print(('PASS' if r['pass'] else 'FAIL'), r['test'], r['got'], r['want'], r['err'])
print('ALL', 'PASS' if ok else 'FAIL'); sys.exit(0 if ok else 1)
