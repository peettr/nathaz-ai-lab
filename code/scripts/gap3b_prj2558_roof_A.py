"""L22.10 ③b（12-01，方案 `05_Projects/L22.10_低层住宅风致共振/00_启动方案_增补_缺口3b_PRJ2558带宽_20261201.md`，判据开跑前写定）。
数据：DesignSafe PRJ-2558 EVT02 低层 WERFL 1:50 模型，Low-Site01-Avg（0030302S0001）、Low-Site02-Avg（0030302S0004），各 0–90° 7 个风向。
压力：Scanivalve/TimeSeries/PressTotal（管路修正后，格式说明 R01 p.1），同文件 PressRaw 只用于估修正增益；采样率读文件 SampleRate；参考风速 Reference.U（檐高，Testing plan 表 3）。
测点：Tap Layout xlsx（`m1_results/prj2558_taps_lowrise.csv`），屋面 = face 5、6（102 孔），平面从属面积 = 1 mm 像素最近测点（各坡面内），屋脊 x=0 分半。
荷载：F(t)=Σ p_i A_i/ΣA_i（whole；half5、half6）；只用平均值与脉动，单位抵消。
带宽：S 先 5 Hz 滑动中位去尖峰；f_noise = 谱 ≥10×(0.8·Nyquist–Nyquist 段中位) 的最高频率；
      f_gain = 修正幅值增益 √(S_Total/S_Raw)（单测点谱中位）首次 >10 的频率；f_lim = min(f_noise, f_gain)。f*_lim = f_lim·H_m/U_ref，H_m=0.080 m。
A：与 M2 同定义（m2_resonance_A.py）：X̂_B=X̄+3.5σ_B，X̂=X̄+√((3.5σ_B)²+(r·3.5)²σ_R²)，σ_R²=(π/4ζ)·f1·S(f1)，A=X̂/X̂_B−1，r=g_R/g_B∈{1,1.15}。
目标：替代参数在 U=25/35/45 m/s，f*=n1·H/U，H=4.0 m（足尺，0.080×50）；f*>f*_lim 记带宽外。
用法：python3 -I gap3b_prj2558_roof_A.py <mat 目录> <taps.csv> <输出目录>"""
import sys, os, glob, json, math, csv
import numpy as np, h5py
from scipy.signal import welch
from scipy.ndimage import median_filter
root, tabf, out = sys.argv[1:4]; os.makedirs(out, exist_ok=True)
Hm, Hfs = 0.080, 4.0
P = [('Suzuki2012 轻木', 19.2, .033), ('SCI P354 L2 轻钢', 14.0, .066)] + [('Faircloth CLT ' + t, f, z / 100) for t, f, z in [
    ('TF1', 8.83, 3.24), ('TF2', 8.03, 3.00), ('TF3', 3.51, 3.00), ('TF4', 4.37, 3.36), ('TF5', 4.81, 4.04), ('TF6', 5.87, 4.34), ('TF7', 6.39, 4.78), ('TF8', 5.67, 3.24), ('TF9', 6.29, 3.70),
    ('TF10', 6.75, 4.35), ('TF11', 7.44, 4.72), ('TF12', 7.76, 5.46), ('TF13', 3.33, 1.09), ('TF14', 6.00, 1.75), ('TF15', 4.00, 0.95), ('TF16', 5.00, 2.12), ('TF17', 8.41, 2.26), ('TF18', 6.44, 2.12)]]
T = list(csv.DictReader(open(tabf)))
mod = np.array([int(r['module']) for r in T]); ch = np.array([int(r['channel']) for r in T]); face = np.array([int(r['face']) for r in T])
x = np.array([float(r['x_mm']) for r in T]); y = np.array([float(r['y_mm']) for r in T])
roof = np.where((face == 5) | (face == 6))[0]
# 从属面积：屋面平面 x∈[-91.44,91.44]，y∈[-137.16,137.16] mm，1 mm 像素，坡面内最近测点
gx, gy = np.meshgrid(np.arange(-91.44, 91.44, 1.0) + .5, np.arange(-137.16, 137.16, 1.0) + .5)
Ai = np.zeros(len(T))
for fc, sel in ((5, gx < 0), (6, gx >= 0)):
    idx = roof[face[roof] == fc]; px, py = gx[sel], gy[sel]
    d = (px[:, None] - x[idx][None, :]) ** 2 + (py[:, None] - y[idx][None, :]) ** 2
    np.add.at(Ai, idx[np.argmin(d, 1)], 1.0)
loads = {'whole': roof, 'half5': roof[face[roof] == 5], 'half6': roof[face[roof] == 6]}
def sm(S, fr):
    k = max(3, int(round(5.0 / (fr[1] - fr[0]))) | 1); return median_filter(S, size=k, mode='nearest')
R = {'Hm': Hm, 'Hfs': Hfs, 'params': P, 'roof_area_mm2': float(Ai[roof].sum()), 'cases': {}}
files = sorted(glob.glob(os.path.join(root, '0030302S000[14]-*.mat')))
for fn in files:
    with h5py.File(fn, 'r') as f:
        S_ = f['Scanivalve']; fs = float(np.array(S_['TimeSeries/SampleRate']).ravel()[0]); U = float(np.array(S_['Reference/U']).ravel()[0])
        hd = [f[r[0]][()] for r in S_['TimeSeries/Headers'][()]]
        PT = np.array(S_['TimeSeries/PressTotal'], dtype=float); PR = np.array(S_['TimeSeries/PressRaw'], dtype=float)
    # Headers -> (module, channel)，按此与 xlsx 对行
    hdr = [''.join(chr(c) for c in np.array(h).ravel()) for h in hd]
    keys = []
    for h in hdr:
        nums = [int(s) for s in ''.join(c if c.isdigit() else ' ' for c in h).split()]
        keys.append((nums[0], nums[1]) if len(nums) >= 2 else None)
    order = []
    for m_, c_ in zip(mod, ch):
        order.append(keys.index((m_, c_)) if (m_, c_) in keys else -1)
    order = np.array(order)
    if (order < 0).any(): print('HEADER_MISMATCH', os.path.basename(fn), hdr[:3]); sys.exit(7)
    PT, PR = PT[order], PR[order]
    nper = 4096; fr, ST = welch(PT[roof] - PT[roof].mean(1, keepdims=True), fs=fs, nperseg=nper, axis=1); _, SR = welch(PR[roof] - PR[roof].mean(1, keepdims=True), fs=fs, nperseg=nper, axis=1)
    gain = np.sqrt(np.median(ST, 0) / np.maximum(np.median(SR, 0), 1e-30))
    bad = np.where((gain > 10) & (fr > 1.0))[0]; f_gain = float(fr[bad[0]]) if len(bad) else float(fr[-1])
    rc = {'fs': fs, 'U_ref': U, 'HU': Hm / U, 'f_gain': f_gain, 'loads': {}}
    for ln, idx in loads.items():
        w = Ai[idx] / Ai[idx].sum(); F = PT[idx].T @ w
        fr, S = welch(F - F.mean(), fs=fs, nperseg=nper); Ss = sm(S, fr)
        nf = np.median(S[(fr >= 0.8 * fs / 2)]); okf = np.where(Ss >= 10 * nf)[0]
        f_noise = float(fr[okf[-1]]) if len(okf) else 0.0; flim = min(f_noise, f_gain)
        xm, sB = abs(F.mean()), F.std(); fstar = fr * Hm / U; fSs = fr * Ss
        A = {}
        for name, n1, z in P:
            for Uf in (25, 35, 45):
                t = n1 * Hfs / Uf; f1 = t * U / Hm
                if f1 > flim or f1 < fr[1]: A[f'{name}|{Uf}'] = None; continue
                v = math.exp(np.interp(math.log(t), np.log(fstar[1:]), np.log(np.maximum(fSs[1:], 1e-300))))
                row = []
                for r in (1.0, 1.15):
                    sR2 = math.pi / (4 * z) * v; XB = xm + 3.5 * sB; X = xm + math.sqrt((3.5 * sB) ** 2 + (r * 3.5) ** 2 * sR2); row.append(X / XB - 1)
                A[f'{name}|{Uf}'] = row
        rc['loads'][ln] = {'mean': float(F.mean()), 'std': float(sB), 'f_noise': f_noise, 'flim': flim, 'flim_fstar': flim * Hm / U, 'A': A}
    R['cases'][os.path.basename(fn)] = rc
    print('done', len(R['cases']), os.path.basename(fn), 'U=%.2f fs=%.1f f_gain=%.1f flim_whole=%.1f f*lim=%.3f' % (U, fs, f_gain, rc['loads']['whole']['flim'], rc['loads']['whole']['flim_fstar']), flush=True)
json.dump(R, open(os.path.join(out, 'gap3b_prj2558_roof_A.json'), 'w'))
# 摘要
L = []
L.append('PRJ-2558 低层 WERFL 1:50，Site01-Avg + Site02-Avg 7 风向，屋面上拔（whole/half5/half6），件数=%d；f*=n1·4.0/U' % len(R['cases']))
for ln in loads:
    fl = [c['loads'][ln]['flim_fstar'] for c in R['cases'].values()]
    L.append(f'[{ln}] f*_lim 件中位 {np.median(fl):.3f}，范围 {min(fl):.3f}–{max(fl):.3f}')
    for name, n1, z in P:
        for Uf in (25, 35, 45):
            v = [c['loads'][ln]['A'][f'{name}|{Uf}'] for c in R['cases'].values()]; v = [a for a in v if a is not None]
            tgt = n1 * Hfs / Uf
            s = f'  {name:20s} {n1:5.2f} Hz ζ={z*100:.2f}% U={Uf} f*={tgt:.3f}: 带宽内 {len(v):2d}/{len(R["cases"])}'
            if v:
                a1 = 100 * np.array([a[0] for a in v]); a2 = 100 * np.array([a[1] for a in v])
                s += f' | A%(g_R/g_B=1) 中位 {np.median(a1):.2f} 最大 {a1.max():.2f} | (1.15) 中位 {np.median(a2):.2f}'
            L.append(s)
open(os.path.join(out, 'gap3b_prj2558_roof_A_summary.txt'), 'w').write('\n'.join(L) + '\n'); print('\n'.join(L[:4]))
