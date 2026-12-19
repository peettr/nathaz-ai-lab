#!/usr/bin/env python3
"""R50.2 S0-c G0：把 TPU 低层库来流幂律 U ∝ z^0.20（R25 回复：AIJ 第 III 类，说明文档 p.1）拟合成对数律 U = u*/κ ln((z+z0)/z0)。
拟合范围 = 方案 §3.1 的判读高度「首层中心到 3H_max」，H_max = 16 m（立方体）→ 48 m；下限取 1 m（足尺）作基准，另报 0.5、2 m 敏感性。
目标：相对误差平方和最小（对数间隔高度、等权）。u* 由 z_ref = 8 m 处 U = 10 m/s 定（v1 参考），z0 与归一无关。"""
import numpy as np, json
from scipy.optimize import minimize_scalar
k = 0.41; a = 0.20; zr, Ur = 8.0, 10.0
def fit(zlo, zhi=48.0):
    z = np.geomspace(zlo, zhi, 200); Up = Ur * (z / zr) ** a
    def err(lz0):
        z0 = np.exp(lz0); f = np.log((z + z0) / z0); us = np.sum(Up * f) / np.sum(f * f) * k  # 最小二乘 u*（未归一）
        return np.sum(((us / k * f) - Up) ** 2 / Up ** 2), us
    r = minimize_scalar(lambda q: err(q)[0], bounds=(np.log(1e-5), np.log(2.0)), method='bounded')
    z0 = float(np.exp(r.x)); us = err(r.x)[1]; Ul = us / k * np.log((z + z0) / z0); rel = (Ul - Up) / Up
    return {'z_range': [zlo, zhi], 'z0': z0, 'u_star': float(us), 'ks=30z0': 30 * z0, 'd0=0.03ks': 0.9 * z0,
            'rel_err_rms': float(np.sqrt(np.mean(rel ** 2))), 'rel_err_max': float(np.max(np.abs(rel))),
            'U_log_at_8m': float(us / k * np.log((8 + z0) / z0))}
out = {str(lo): fit(lo) for lo in (0.5, 1.0, 2.0)}
print(json.dumps(out, indent=1)); json.dump(out, open('g0_z0_fit.json', 'w'), indent=1)
