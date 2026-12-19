"""L22.10 ④ Q1 独立复核（12-13，方案 `05_Projects/L22.10_低层住宅风致共振/00_启动方案_增补_Q1独立复核_PRJ2558基底剪力_20261213.md`，判据开跑前写定）。
数据：PRJ-2558 EVT02 WERFL 1:50 单层，Low-Site01-Avg、Site02-Avg 各 7 风向（14 件）。压力用 Scanivalve/TimeSeries/PressDyn（= PressTotal − Reference.Ps）。
墙面 face 1（y=−137.16 mm）、3（y=+137.16）、2（x=−91.44）、4（x=+91.44）；从属面积 = 各墙面内 1 mm 像素最近测点，墙高 z∈[0, 80] mm（假设，模型檐高）。
基底剪力：Fx = Σ_face2 p·A − Σ_face4 p·A；Fy = Σ_face1 p·A − Σ_face3 p·A；主轴分量 = |均值| 较大者（同 C1）。
带宽：同 ③b（5 Hz 滑动中位去尖峰后，谱 ≥10×(0.8·Nyquist–Nyquist 中位) 的最高频率；修正增益 √(S_Total/S_Raw)（墙面单测点谱中位）首次 >10 的频率；取 min）。f*_lim = f_lim·H_m/U_ref，H_m=0.080 m。
A 同 C1：X̂_B=X̄+3.5σ_B，X̂=X̄+√((3.5σ_B)²+(r·3.5)²σ_R²)，σ_R²=(π/4ζ)·f1·S(f1)（原始 Welch 谱，log 插值），r∈{1,1.15}；目标 f*=n1·4.0/U，U∈{25,35,45}。
用法：python3 -I q1_prj2558_baseshear.py <mat 目录> <taps.csv> <输出目录>"""
import sys, os, glob, json, math, csv
import numpy as np, h5py
from scipy.signal import welch
from scipy.ndimage import median_filter
root, tabf, out = sys.argv[1:4]; os.makedirs(out, exist_ok=True)
Hm, Hfs = 0.080, 4.0
P = [('Matsunami IS 桁', 3.7, .039), ('Matsunami IS 梁', 4.7, .036), ('Matsunami NK 桁', 5.3, .032), ('Matsunami NK 梁', 4.2, .040),
     ('Matsunami IK 桁', 3.9, .031), ('Matsunami IK 梁', 3.3, .036), ('Matsunami NH 桁', 3.0, .047), ('Matsunami NH 梁', 3.3, .034),
     ('Matsunami SK 桁', 4.4, .022), ('Matsunami SK 梁', 4.2, .039), ('Matsunami NM 桁', 3.8, .031), ('Matsunami NM 梁', 3.8, .048),
     ('Matsunami SB 桁', 4.3, .033), ('Matsunami SB 梁', 4.0, .030), ('Matsunami IR 桁', 2.5, .081), ('Matsunami IR 梁', 2.7, .031),
     ('Hafeez B30 横', 5.00, .019), ('Hafeez B30 纵', 8.33, .013), ('Hafeez B36', 6.67, .073), ('Hafeez B38', 8.33, .040), ('Hafeez B39', 5.88, .034),
     ('Hirashima86 S-6', 9.6, .051), ('Hirashima86 S-14', 7.3, .035), ('组合假设 3 Hz+2%（非成对）', 3.0, .020)]
T = list(csv.DictReader(open(tabf)))
mod = np.array([int(r['module']) for r in T]); ch = np.array([int(r['channel']) for r in T]); face = np.array([int(r['face']) for r in T])
x = np.array([float(r['x_mm']) for r in T]); y = np.array([float(r['y_mm']) for r in T]); z = np.array([float(r['z_mm']) for r in T])
Ai = np.zeros(len(T)); sgn = np.zeros(len(T)); axis = np.full(len(T), '', dtype=object)
for fc, hc, lo, hi, ax, sg in ((1, x, -91.44, 91.44, 'y', +1), (3, x, -91.44, 91.44, 'y', -1), (2, y, -137.16, 137.16, 'x', +1), (4, y, -137.16, 137.16, 'x', -1)):
    idx = np.where(face == fc)[0]
    gh, gz = np.meshgrid(np.arange(lo, hi, 1.0) + .5, np.arange(0, 80, 1.0) + .5)
    d = (gh.ravel()[:, None] - hc[idx][None, :]) ** 2 + (gz.ravel()[:, None] - z[idx][None, :]) ** 2
    np.add.at(Ai, idx[np.argmin(d, 1)], 1.0); sgn[idx] = sg; axis[idx] = ax
wx = np.where(axis == 'x')[0]; wy = np.where(axis == 'y')[0]
def sm(S, fr):
    k = max(3, int(round(5.0 / (fr[1] - fr[0]))) | 1); return median_filter(S, size=k, mode='nearest')
R = {'Hm': Hm, 'Hfs': Hfs, 'pairs': P, 'wall_area_mm2': {'x': float(Ai[wx].sum()), 'y': float(Ai[wy].sum())}, 'cases': {}}
for fn in sorted(glob.glob(os.path.join(root, '0030302S000[14]-*.mat'))):
    with h5py.File(fn, 'r') as f:
        S_ = f['Scanivalve']; fs = float(np.array(S_['TimeSeries/SampleRate']).ravel()[0]); U = float(np.array(S_['Reference/U']).ravel()[0])
        hdr = [''.join(chr(c) for c in np.array(f[r[0]]).ravel()) for r in S_['TimeSeries/Headers'][()]]
        PD = np.array(S_['TimeSeries/PressDyn'], dtype=float); PT = np.array(S_['TimeSeries/PressTotal'], dtype=float); PR = np.array(S_['TimeSeries/PressRaw'], dtype=float)
    keys = [tuple(int(s) for s in ''.join(c if c.isdigit() else ' ' for c in h).split()[:2]) for h in hdr]
    try: o = np.array([keys.index((m_, c_)) for m_, c_ in zip(mod, ch)])
    except ValueError: print('HEADER_MISMATCH', fn); sys.exit(7)
    PD, PT, PR = PD[o], PT[o], PR[o]
    walls = np.concatenate([wx, wy]); nper = 4096
    fr, ST = welch(PT[walls] - PT[walls].mean(1, keepdims=True), fs=fs, nperseg=nper, axis=1); _, SR = welch(PR[walls] - PR[walls].mean(1, keepdims=True), fs=fs, nperseg=nper, axis=1)
    gain = np.sqrt(np.median(ST, 0) / np.maximum(np.median(SR, 0), 1e-30)); bad = np.where((gain > 10) & (fr > 1.0))[0]; f_gain = float(fr[bad[0]]) if len(bad) else float(fr[-1])
    Fx = PD[wx].T @ (Ai[wx] * sgn[wx]) * 1e-6; Fy = PD[wy].T @ (Ai[wy] * sgn[wy]) * 1e-6   # N（面积 mm²→m²）
    main = 'x' if abs(Fx.mean()) >= abs(Fy.mean()) else 'y'; F = Fx if main == 'x' else Fy
    fr, S = welch(F - F.mean(), fs=fs, nperseg=nper); Ss = sm(S, fr)
    nf = np.median(S[fr >= 0.8 * fs / 2]); okf = np.where(Ss >= 10 * nf)[0]; f_noise = float(fr[okf[-1]]) if len(okf) else 0.0; flim = min(f_noise, f_gain)
    xm, sB = abs(F.mean()), F.std(); fstar = fr * Hm / U; fS = fr * S; A = {}
    for name, n1, zt in P:
        for Uf in (25, 35, 45):
            t = n1 * Hfs / Uf; f1 = t * U / Hm
            if f1 > flim or f1 < fr[1]: A[f'{name}|{Uf}'] = None; continue
            v = math.exp(np.interp(math.log(t), np.log(fstar[1:]), np.log(np.maximum(fS[1:], 1e-300))))
            A[f'{name}|{Uf}'] = [(xm + math.sqrt((3.5 * sB) ** 2 + (r * 3.5) ** 2 * math.pi / (4 * zt) * v)) / (xm + 3.5 * sB) - 1 for r in (1.0, 1.15)]
    R['cases'][os.path.basename(fn)] = {'fs': fs, 'U_ref': U, 'main': main, 'Fx_mean': float(Fx.mean()), 'Fy_mean': float(Fy.mean()), 'mean': float(F.mean()), 'std': float(sB),
                                        'f_gain': f_gain, 'f_noise': f_noise, 'flim': flim, 'flim_fstar': flim * Hm / U, 'A': A}
    print('done', len(R['cases']), os.path.basename(fn), 'main=%s mean=%.3f std=%.3f flim=%.1f f*lim=%.3f' % (main, F.mean(), sB, flim, flim * Hm / U), flush=True)
json.dump(R, open(os.path.join(out, 'q1_prj2558_baseshear.json'), 'w'))
L = ['PRJ-2558 WERFL 1:50 单层主轴基底剪力（PressDyn，墙面从属面积），14 件；f*=n1·4.0/U', 'f*_lim 件中位 %.3f，范围 %.3f–%.3f' % tuple(np.percentile([c['flim_fstar'] for c in R['cases'].values()], [50, 0, 100]))]
for name, n1, zt in P:
    for Uf in (25, 35, 45):
        v = [c['A'][f'{name}|{Uf}'] for c in R['cases'].values()]; v = [a for a in v if a is not None]
        s = f'{name:26s} {n1:5.2f} Hz ζ={zt*100:.1f}% U={Uf} f*={n1*Hfs/Uf:.3f}: 带宽内 {len(v):2d}/14'
        if v: a1 = 100 * np.array([a[0] for a in v]); a2 = 100 * np.array([a[1] for a in v]); s += f' | A%(1) 中位 {np.median(a1):.2f} 最大 {a1.max():.2f} | (1.15) 中位 {np.median(a2):.2f} 最大 {a2.max():.2f}'
        L.append(s)
open(os.path.join(out, 'q1_prj2558_baseshear_summary.txt'), 'w').write('\n'.join(L) + '\n'); print('\n'.join(L[:2]))
