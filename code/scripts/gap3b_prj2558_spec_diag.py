"""L22.10 ③b 诊断（12-01）：1847733 得整屋面 f*_lim 仅 0.25–0.29（模型 30–35 Hz）。拆原因：30 Hz 以上是否为仪器噪声平台。
对 2 件（0030302S0001-000、0030302S0004-045）输出：整屋面/半屋面 F 与单测点中位的 PressTotal、PressRaw 谱（Pa²/Hz）在选定频率的值、
高频平台（250–313 Hz 中位）、谱/平台之比；参考动压 q=½ρU²。只读，输出 txt。用法：<mat目录> <taps.csv> <输出 txt>"""
import sys, csv, math
import numpy as np, h5py
from scipy.signal import welch
root, tabf, outf = sys.argv[1:4]
T = list(csv.DictReader(open(tabf))); mod = np.array([int(r['module']) for r in T]); ch = np.array([int(r['channel']) for r in T]); face = np.array([int(r['face']) for r in T])
roof = np.where((face == 5) | (face == 6))[0]
FQ = [2, 5, 10, 15, 20, 30, 40, 60, 80, 100, 150, 200, 250, 300]
L = []
for nm in ('0030302S0001-000.mat', '0030302S0004-045.mat'):
    with h5py.File(f'{root}/{nm}', 'r') as f:
        S_ = f['Scanivalve']; fs = float(np.array(S_['TimeSeries/SampleRate']).ravel()[0]); U = float(np.array(S_['Reference/U']).ravel()[0]); rho = float(np.array(S_['Reference/rho']).ravel()[0])
        hdr = [''.join(chr(c) for c in np.array(f[r[0]]).ravel()) for r in S_['TimeSeries/Headers'][()]]
        PT = np.array(S_['TimeSeries/PressTotal'], float); PR = np.array(S_['TimeSeries/PressRaw'], float)
    keys = [tuple(int(s) for s in ''.join(c if c.isdigit() else ' ' for c in h).split()[:2]) for h in hdr]
    o = np.array([keys.index((m, c)) for m, c in zip(mod, ch)]); PT, PR = PT[o], PR[o]
    q = 0.5 * rho * U ** 2
    L.append(f'== {nm}  fs={fs} U={U:.2f} rho={rho:.3f} q={q:.1f} Pa  N={PT.shape[1]}')
    for lab, idx in (('whole', roof), ('half5', roof[face[roof] == 5]), ('half6', roof[face[roof] == 6])):
        for kind, X in (('Total', PT), ('Raw', PR)):
            F = X[idx].mean(0); fr, S = welch(F - F.mean(), fs=fs, nperseg=4096)
            nf = np.median(S[fr >= 250]); v = [np.median(S[(fr >= q_ * 0.9) & (fr <= q_ * 1.1)]) for q_ in FQ]
            L.append(f'{lab:6s} {kind:5s} σ={F.std():.3f} Pa  平台={nf:.3e} Pa²/Hz  S/平台 @ ' + ' '.join(f'{q_}:{x/nf:.3g}' for q_, x in zip(FQ, v)))
    fr, S = welch(PT[roof] - PT[roof].mean(1, keepdims=True), fs=fs, nperseg=4096, axis=1); Sm = np.median(S, 0); nf = np.median(Sm[fr >= 250])
    L.append('单测点中位 Total 平台=%.3e  S/平台 @ ' % nf + ' '.join(f'{q_}:{np.median(Sm[(fr >= q_*0.9)&(fr <= q_*1.1)])/nf:.3g}' for q_ in FQ))
    L.append('f* = f·0.080/U：' + ' '.join(f'{q_}Hz→{q_*0.08/U:.3f}' for q_ in (30, 60, 100, 150, 250)))
open(outf, 'w').write('\n'.join(L) + '\n')
