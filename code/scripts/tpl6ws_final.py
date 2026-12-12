"""L26.3 tpl6ws (warm-start re-enumeration, appendix 判据冻结_tpl6_附录_热启动重算_20261208.md): same reading as tpl6_final_v3.py, input results/tpl6ws/*_ws.json.
L26.3 tpl6: resolution curve (training cases x noise factor). Per cell the reading is exactly tpl5's (frozen 8464a12b...):
per noise seed pick min-BIC structure (ties <= 1e-6 -> fewer constants; still tied -> 并列, not counted);
S = largest identical group; A: S>=3 & group == V*; B: S<=2 or <3 done; C: S>=3 & group != V*;
resolvable = selected V* and BIC(second) - BIC(selected) >= 2; a cell PASSES = A and >= 3 resolvable seeds.
Cells from tpl5 (N=17: f1, f0.5) and tpl6 (results/tpl6/enum_N{N}_f{fac}_s{seed}.json).
v3 (12-08, review dc8dbcf9): N22 plotted as separate markers (not joined: not nested with 17/34); header names this script; outputs *_v3.
v2 (12-08, review 9cbd904a): identical reading; outputs *_v2 (v1 files kept); N22 = all 22 real cases trained (scheme ALL22, no holdout);
plot offsets overlapping labels. Usage: python tpl6_final_v3.py <L26.3 dir>"""
import collections, glob, json, math, os, re, sys
import numpy as np
B = sys.argv[1]; sys.path.insert(0, os.path.join(B, 'scripts'))
from common import load, split
_src = open(os.path.join(B, 'scripts', 'make_syn3.py')).read().split('raw = pd.read_csv')[0]; _ns = {}; exec(_src, _ns)
TRUE = [['L2'], ['L1', 'L3'], ['L2'], ['L1'], ['L3']]; NAME = {'L1': 0, 'L2': 1, 'L3': 2}
key = lambda V: json.dumps([sorted(v) for v in V]); tcode = [sum(1 << NAME[v] for v in Vk) for Vk in TRUE]
TIE, DB, SIG = 1e-6, 2.0, 0.0466


def local(dd):
    return re.sub(r'^/content/tpl[56]', os.path.join(B, 'tpl3'), dd)


def seed_row(f):
    d = json.load(open(f)); al = d['all']; b0 = al[0][2]
    tied = [a for a in al if a[2] - b0 <= TIE]; pick = min(tied, key=lambda a: a[1])
    tie_left = sum(1 for a in tied if a[1] == pick[1]) > 1
    V = [[k for k, j in NAME.items() if m >> j & 1] for m in pick[0]]
    second = next(a for a in al if a[0] != pick[0]); star = next((a for a in al if a[0] == tcode), None)
    dfull = load(os.path.join(local(d['data_dir']), 'tpu_stats.csv'))
    tr = dfull if d.get('scheme') == 'ALL22' else split(dfull, 'H1')[0]          # N = 22 add-on cell trains on all 22 cases
    e = _ns['clean'](tr) - tr.mean_f3_aw.values; n = len(tr); bic0 = n * math.log(float(e @ e) / n) + 11 * math.log(n)
    found = key(V) == key(TRUE) and not tie_left
    return dict(V=key(V), tie=tie_left, found=found, dsec=second[2] - pick[2], rank=1 + sum(1 for a in al if star and a[2] < star[2]),
                dstar=(star[2] - pick[2]) if star else float('nan'), fitok=bool(star and star[2] <= bic0 + 1e-9), n=n, secs=d['seconds'])


def cell(files):
    rows = [seed_row(f) for f in sorted(files)]
    cnt = collections.Counter(r['V'] for r in rows if not r['tie']); topV, S = cnt.most_common(1)[0] if cnt else ('—', 0)
    cls = 'B' if len(rows) < 3 or S <= 2 else ('A' if topV == key(TRUE) else 'C')
    res = sum(r['found'] and r['dsec'] >= DB for r in rows)
    return dict(rows=rows, S=S, cls=cls, res=res, found=sum(r['found'] for r in rows), passed=cls == 'A' and res >= 3,
                fitbad=sum(not r['fitok'] for r in rows), n=rows[0]['n'] if rows else None)


cells = {}
for fac, tag in (('1', 'f1'), ('0.5', 'f0.5')):
    fs = glob.glob(os.path.join(B, 'results', 'tpl6ws', f'enum_{tag}_s*_ws.json'))
    if fs: cells[(17, float(fac))] = cell(fs)
for f in glob.glob(os.path.join(B, 'results', 'tpl6ws', 'enum_N*_f*_s*_ws.json')):  # includes the N22 add-on cell
    m = re.search(r'enum_N(\d+)_f([\d.]+)_s\d+_ws\.json$', f); cells.setdefault((int(m.group(1)), float(m.group(2))), [])
for k in [k for k, v in cells.items() if isinstance(v, list)]:
    cells[k] = cell(glob.glob(os.path.join(B, 'results', 'tpl6ws', f'enum_N{k[0]}_f{k[1]:g}_s*_ws.json')))
out = ['# L26.3 tpl6 分辨力曲线（热启动重算 *_ws.json；程序 scripts/tpl6ws_final.py；判读沿用 tpl5 冻结 8464a12b…）', '',
       '| 训练算例 N | 训练行 | 噪声 | 完成 | S | 类别 | 选中 V* | 可分辨（选中 V* 且 ΔBIC≥2） | 过关 | 各种子 ΔBIC（第二名−选中） | V* 名次 | 拟合检查未过 |', '|' + '---|' * 12]
for k in sorted(cells):
    c = cells[k]; r = c['rows']
    out.append(f"| {k[0]} | {c['n']} | {k[1]:g}σ | {len(r)}/5 | {c['S']} | {c['cls']} | {c['found']}/5 | {c['res']}/5 | {'是' if c['passed'] else '否'} | "
               + ', '.join(f"{x['dsec']:.2f}" for x in r) + ' | ' + ', '.join(str(x['rank']) for x in r) + f" | {c['fitbad']} |")
txt = '\n'.join(out); print(txt); os.makedirs(os.path.join(B, 'results', 'tpl6ws'), exist_ok=True)
open(os.path.join(B, 'results', 'tpl6ws', 'tpl6ws_curve.md'), 'w').write(txt + '\n')
json.dump({f'{k[0]}|{k[1]:g}': {kk: v for kk, v in c.items()} for k, c in cells.items()},
          open(os.path.join(B, 'results', 'tpl6ws', 'tpl6ws_curve.json'), 'w'), indent=1)
try:
    import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
    for fp in ('Noto Sans CJK SC', 'WenQuanYi Zen Hei', 'SimHei'):
        if fp in {f.name for f in matplotlib.font_manager.fontManager.ttflist}: plt.rcParams['font.family'] = fp; break
    fig, ax = plt.subplots(figsize=(6, 4))
    for fac, col in ((1.0, '#1f4e79'), (0.75, '#2e7d32'), (0.5, '#b26a00')):
        ks = sorted(k for k in cells if k[1] == fac)
        if not ks: continue
        dx = {1.0: -0.6, 0.75: 0.6, 0.5: 0}[fac]; kl = [k for k in ks if k[0] != 22]; k22 = [k for k in ks if k[0] == 22]
        ax.plot([k[0] + dx for k in kl], [cells[k]['res'] for k in kl], 'o-', color=col, label=f'噪声 {fac:g}σ')
        if k22: ax.plot([22 + dx], [cells[k22[0]]['res']], 's', mfc='none', color=col, ms=8, label=f'N=22 真实全库（不嵌套）{fac:g}σ')
        for k in ks: ax.annotate(cells[k]['cls'], (k[0] + dx, cells[k]['res']), textcoords='offset points', xytext=(5, 5 + 9 * [1.0, 0.75, 0.5].index(fac)), color=col)
    ax.axhline(3, ls='--', color='grey', lw=1); ax.text(17, 3.1, '过关线：≥3/5 可分辨（且 A）', color='grey', fontsize=8)
    ax.set_xscale('log', base=2); ax.set_xticks([17, 22, 34, 68]); ax.set_xticklabels(['17', '22', '34', '68'])
    ax.set_xlabel('训练算例数 N（17=真实 H1 训练；22=真实全库全训练；34=17 真实+17 合成几何）'); ax.set_ylabel('可分辨的噪声种子数（/5）'); ax.set_ylim(-0.3, 5.3)
    ax.set_title('合成 mean_f3：幂律模型族 + BIC 的分辨力（热启动重算，嵌套单调已验收）\n数据：TPU 孤立高层风压库（几何）+ 已知真值合成目标', fontsize=8); ax.legend(fontsize=8)
    fig.tight_layout(); fig.savefig(os.path.join(B, 'results', 'tpl6ws', 'tpl6ws_curve.png'), dpi=150)
except Exception as e:
    print('plot failed:', e)
