"""L22.10 网站图文报告 v2 新增配图（12-16）。只读已存结果文件，秒级。
 fig6 导纳比 χ²/χ²_V：左 PRJ-5592 SH12 屋面上拔 2.8/11.7/58 m² 窗件中位；右 迎风墙整面 原（屋面高参照）/A 法/B 法 17 ft。
 fig7 CLT 楼盖参数作屋盖替代：屋面上拔共振增量 A 件中位随风速（TPU、PRJ-5592、PRJ-2558 更正后）。
用法：python report_figs_20261216.py <m2_out> <figs 目录> <numbers.json>"""
import sys, os, json, re
import numpy as np
import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib import font_manager
for _f in ['./Windows/Fonts/NotoSansSC-VF.ttf', './Windows/Fonts/msyh.ttc']:
    if os.path.exists(_f): font_manager.fontManager.addfont(_f)
plt.rcParams['font.sans-serif'] = ['Noto Sans SC', 'Microsoft YaHei', 'DejaVu Sans']; plt.rcParams['axes.unicode_minus'] = False
src, figd, numf = sys.argv[1:4]; os.makedirs(figd, exist_ok=True)
C1, C2, C3, INK, MUTED, GRID = '#2a78d6', '#eb6834', '#1baf7a', '#1f1f1e', '#6b6a65', '#e4e3df'
def style(ax):
    for s in ['top', 'right']: ax.spines[s].set_visible(False)
    for s in ['left', 'bottom']: ax.spines[s].set_color(MUTED)
    ax.tick_params(colors=MUTED); ax.grid(axis='y', color=GRID, lw=0.8); ax.set_axisbelow(True)
NUM = {}
pts = [0.1, 0.2, 0.4, 0.6, 0.8, 1.0, 1.2]
def med(J, key, sel=lambda k: k.startswith('A20SH12')):
    FG = np.array(J['fstar_grid']); ix = [int(np.argmin(abs(FG - p))) for p in pts]
    r = np.array([[np.nan if x is None else x for x in v[key]['ratio_med']] for k, v in J['cases'].items() if sel(k)], float)[:, ix]
    with np.errstate(all='ignore'): return np.nanmedian(r, 0)
Q = json.load(open(f'{src}/m3_q3_admittance_prj.json')); W = json.load(open(f'{src}/m3_q3_walls_prj.json')); WA = json.load(open(f'{src}/gap1_walls_SH07probe.json'))
# 屋面只画 C8 审过的 f*=0.2–1.0
roof = {'2.8 m²': med(Q, '2.0'), '11.7 m²': med(Q, '4.0'), '58 m²（整半屋面）': med(Q, 'whole')}
wall = {'屋面高参照（原）': med(W, 'windward|whole'), '近墙面探头（A 法）': med(WA, 'windward|whole')}
wall['幂律换到 17 ft（B 法）'] = wall['屋面高参照（原）'] * (0.0900984 / 0.110978) ** 2
fig, axs = plt.subplots(1, 2, figsize=(10, 4.2), sharey=True)
for ax, D, ttl in ((axs[0], roof, '屋面上拔（架空 12 ft，13 件中位）'), (axs[1], wall, '迎风墙整面（13 件中位）')):
    for (lab, v), c, mk in zip(D.items(), (C1, C2, C3), ('o', 's', '^')):
        m = np.isfinite(v) & ((np.array(pts) >= 0.2) & (np.array(pts) <= 1.0) if D is roof else True); ax.plot(np.array(pts)[m], v[m], color=c, lw=2, marker=mk, ms=8, mec='white', mew=1.5, label=lab)
        NUM[f'{ttl}|{lab}'] = [round(float(x), 3) for x in v]
    ax.axhline(1, color=MUTED, ls='--', lw=1); ax.set_title(ttl, color=INK, fontsize=11); ax.set_xlabel('约化频率 f* = nH/U', color=INK); style(ax); ax.set_xlim(0.05, 1.3); ax.legend(frameon=False, fontsize=9, labelcolor=INK, loc='upper right' if D is roof else 'lower left')
axs[0].set_ylabel('实测导纳 / Vickery 式', color=INK); axs[1].text(1.28, 0.95, '1 = 与 Vickery 式相同', color=MUTED, fontsize=8, ha='right', va='top')
fig.tight_layout(); fig.savefig(f'{figd}/fig6_admittance_ratio.png', dpi=150, bbox_inches='tight'); plt.close(fig)
# fig7
t = open(f'{src}/gap3_roof_vertical_A_v2.txt').read().split('== g_R/g_B=1.15')[0]
dc = open(f'{src}/gap3b_prj2558_roof_A_dyncorr.txt').read()
def tpu_prj(tf):
    out = {'TPU': {}, 'PRJ-5592': {}}
    for l in t.splitlines():
        m = re.match(rf'Faircloth CLT {tf}\s+\S+ Hz ζ=\S+ U=(\d+): TPU\s+(\d+)/\s*(\d+)\s+(\S+)\s+\S+ \| PRJ SH12\s+(\d+)/\s*(\d+)\s+(\S+)', l)
        if m:
            U = int(m.group(1))
            if m.group(4) != '-' and int(m.group(2)) >= m.group(3).__len__() * 0 + int(m.group(3)) / 2: out['TPU'][U] = float(m.group(4))
            if m.group(7) != '-' and int(m.group(5)) >= int(m.group(6)) / 2: out['PRJ-5592'][U] = float(m.group(7))
    out['PRJ-2558'] = {}
    for l in dc.splitlines():
        m = re.match(rf'half5\s+Faircloth CLT {tf}\|(\d+)\s+(\d+)/14 \|\s+\S+ →\s+(\S+)，', l)
        if m and int(m.group(2)) >= 7: out['PRJ-2558'][int(m.group(1))] = float(m.group(3))
    return out
fig, axs = plt.subplots(1, 2, figsize=(10, 4.2), sharey=True)
for ax, (tf, ttl) in zip(axs, (('TF3', 'CLT 3.51 Hz、阻尼 3.0%'), ('TF13', 'CLT 3.33 Hz、阻尼 1.1%'))):
    D = tpu_prj(tf); NUM[tf] = D
    for (lab, v), c, mk in zip(D.items(), (C1, C2, C3), ('o', 's', '^')):
        if not v: continue
        U = sorted(v); ax.plot(U, [v[u] for u in U], color=c, lw=2, marker=mk, ms=8, mec='white', mew=1.5, label=lab)
    for y, s in ((5, '可观 5%'), (2, '可忽略 2%')): ax.axhline(y, color=MUTED, ls='--', lw=1); ax.text(49.5, y + (1.0 if y == 5 else -0.6), s, color=MUTED, fontsize=8, ha='right', va='bottom' if y == 5 else 'top')
    ax.set_title(ttl, color=INK, fontsize=11); ax.set_xlabel('屋面高平均风速 U（m/s）', color=INK); ax.set_xticks([25, 35, 45]); ax.set_xlim(23, 50); style(ax); ax.legend(frameon=False, fontsize=9, labelcolor=INK, loc='upper left')
axs[0].set_ylabel('屋面上拔共振增量 A 件中位（%）', color=INK)
fig.tight_layout(); fig.savefig(f'{figd}/fig7_clt_roof_uplift.png', dpi=150, bbox_inches='tight'); plt.close(fig)
json.dump(NUM, open(numf, 'w'), ensure_ascii=False, indent=1); print(json.dumps(NUM, ensure_ascii=False)[:1500])
