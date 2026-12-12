"""L22.10 采样率敏感性（11-30，委托 #879dd06c）。PRJ-5592 压力文件只有 pDataCorrected，无采样率字段；
数据集自带的 2022 ACWE 论文写 512 Hz（本线所有脚本用 512），期刊 Ibrahim 2024 p.5 写 520 Hz。
若真值为 520 Hz，时间轴缩短为 512/520，模型频率全体乘 r=520/512：
 - f·S(f) 随标签整体平移，σ_B 不变 → 共振增量 A_真(f*)=A_原(f*/r)；带宽上限 f*_lim 乘 r；
 - 截断误差 ε 同理，数值集合不变，只是对应 f1* 标签乘 r；
 - 导纳 χ²=S_F·U²/(4F̄²S_u)：S_F（每 Hz）除以 r，S_u 来自 2500 Hz 风速文件不受影响 → χ²_真(f*)=χ²_原(f*/r)/r，χ²_V 按真 f* 算。
只读已存 json；输出到 stdout。"""
import json, math, sys
import numpy as np
d = sys.argv[1]; r = 520 / 512
li = lambda x, X, Y: np.interp(np.log(x), np.log(X), Y)
print('r=520/512=%.6f' % r)
# 1) 墙面 χ²/χ²_V（C8、C10）SH12 件中位
for fn, lab in (('m3_q3_walls_prj.json', '原屋面探头'), ('gap1_walls_SH07probe.json', 'A 法 SH07 探头')):
    Q = json.load(open(d + '/' + fn)); FG = np.array(Q['fstar_grid']); pts = [0.1, 0.2, 0.4, 0.6, 0.8, 1.0, 1.2]
    for key in ('windward|whole', 'windward|2.0', 'floor|whole'):
        o, t = [], []
        for k, v in Q['cases'].items():
            if not k.startswith('A20SH12'): continue
            c2 = np.array([np.nan if x is None else x for x in v[key]['chi2_med']], float)
            cv = np.array([np.nan if x is None else x for x in v[key]['chiV_med']], float)
            ok = np.isfinite(c2) & np.isfinite(cv) & (c2 > 0)
            if ok.sum() < 3: continue
            o.append([li(p, FG[ok], c2[ok] / cv[ok]) if FG[ok][0] <= p <= FG[ok][-1] else np.nan for p in pts])
            t.append([(math.exp(li(p / r, FG[ok], np.log(c2[ok]))) / r / math.exp(li(p, FG[ok], np.log(cv[ok])))) if FG[ok][0] <= p / r and p <= FG[ok][-1] else np.nan for p in pts])
        with np.errstate(all='ignore'): mo, mt = np.nanmedian(o, 0), np.nanmedian(t, 0)
        print(f'[χ²/χ²_V {lab}] {key:15s} 512: ' + ' '.join('%.4f' % x for x in mo) + ' | 520: ' + ' '.join('%.4f' % x for x in mt) + ' | 比 ' + ' '.join('%.4f' % x for x in mt / mo))
# B 法 17 ft 最低点
Q = json.load(open(d + '/m3_q3_walls_prj.json'))
# 2) 屋面上拔 A（M2 PRJ，ζ=2.6%，g_R/g_B=1）：A_真(f*)/A_原(f*) 件中位，按 f*
P = json.load(open(d + '/m2_A_prj.json')); FS = np.array(P['fstar_grid'])
rat = {}
for k, c in P['cases'].items():
    w = c['res']['whole']; a = np.array([np.nan if x is None else x for x in w['A']['1.0']['0.026']], float); ok = np.isfinite(a) & (a > 0)
    if ok.sum() < 3: continue
    for g in FS[ok]:
        if g / r >= FS[ok][0]: rat.setdefault(round(g, 3), []).append(math.exp(li(g / r, FS[ok], np.log(a[ok]))) / a[ok][list(FS[ok]).index(g)])
print('[M2 PRJ 屋面上拔 A] f*: A(520)/A(512) 件中位 [最小, 最大]')
print('  ' + '; '.join('%.2f: %.4f [%.4f, %.4f]' % (g, np.median(v), min(v), max(v)) for g, v in sorted(rat.items()) if len(v) >= 3 and g in (0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.8, 1.0, 1.2, 1.4)))
# 3) C12 PRJ 列：gap3_roof_vertical_A_v2 的 PRJ 标注 f* 再乘 r（带宽上限同乘），其余不变
src = open(sys.argv[2]).read().replace("18.72 / 21.51, r)", "18.72 / 21.51 * 520 / 512, r)")
import io, contextlib
for tag, s in (('512', open(sys.argv[2]).read()), ('520', src)):
    buf = io.StringIO(); sys_argv = sys.argv; sys.argv = ['x', d]
    with contextlib.redirect_stdout(buf): exec(compile(s, 'gap3v2', 'exec'), {'__name__': 'g'})
    sys.argv = sys_argv
    print(f'[C12 gap3 v2，假定 {tag} Hz，g_R/g_B=1.0，只列 PRJ 列]')
    for line in buf.getvalue().split('== g_R/g_B=1.15')[0].splitlines():
        if 'Hz' in line: print('  ' + line.split(': TPU')[0] + ' | PRJ' + line.split('| PRJ SH12')[1])
# 4) C8 屋面上拔导纳比 χ²/χ²_V（SH12 件中位，f*=0.2–1.0）
Q = json.load(open(d + '/m3_q3_admittance_prj.json')); FG = np.array(Q['fstar_grid']); pts = [0.2, 0.4, 0.6, 0.8, 1.0]
for key in ('whole', '8.0', '4.0', '2.0'):
    o, t = [], []
    for k, v in Q['cases'].items():
        if not k.startswith('A20SH12'): continue
        c2 = np.array([np.nan if x is None else x for x in v[key]['chi2_med']], float); cv = np.array([np.nan if x is None else x for x in v[key]['chiV_med']], float)
        ok = np.isfinite(c2) & np.isfinite(cv) & (c2 > 0)
        if ok.sum() < 3: continue
        o.append([li(p, FG[ok], c2[ok] / cv[ok]) if FG[ok][0] <= p <= FG[ok][-1] else np.nan for p in pts])
        t.append([(math.exp(li(p / r, FG[ok], np.log(c2[ok]))) / r / math.exp(li(p, FG[ok], np.log(cv[ok])))) if FG[ok][0] <= p / r and p <= FG[ok][-1] else np.nan for p in pts])
    with np.errstate(all='ignore'): mo, mt = np.nanmedian(o, 0), np.nanmedian(t, 0)
    print(f'[C8 屋面 χ²/χ²_V] {key:5s} 512: ' + ' '.join('%.3f' % x for x in mo) + ' | 520: ' + ' '.join('%.3f' % x for x in mt))
