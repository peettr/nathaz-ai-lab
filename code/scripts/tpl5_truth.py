"""L26.3 tpl5: true-parameter holdout RMSE / generating sigma per noise seed (provenance for the tpl5 conclusion v2).
Usage: python tpl5_truth.py <L26.3 dir>"""
import glob, json, os, sys
import numpy as np
B = sys.argv[1]; sys.path.insert(0, os.path.join(B, 'scripts'))
from common import load, split
src = open(os.path.join(B, 'scripts', 'make_syn3.py')).read().split('raw = pd.read_csv')[0]; ns = {}; exec(src, ns)
out = ['# tpl5 真值参数（未重拟合）的 H1 留出 RMSE ÷ 生成 σ（程序：scripts/tpl5_truth.py）', '', '| 档 | 种子 | 真值参数 | 选中结构 |', '|---|---|---|---|']
for fac, sig in (('f1', 0.0466), ('f0.5', 0.0233)):
    for s in range(2026, 2031):
        d = load(os.path.join(B, 'tpl3', 'data_tpl5', f'{fac}_s{s}', 'tpu_stats.csv')); tr, te = split(d, 'H1')
        r = float(np.sqrt(np.mean((ns['clean'](te) - te.mean_f3_aw.values) ** 2)))
        j = json.load(open(os.path.join(B, 'results', 'tpl5', f'enum_{fac}_s{s}.json'))); top = j['top'][0]
        out.append(f'| {fac} | {s} | {r / sig:.3f} | {top["rmse_test"] / sig:.3f} |')
txt = '\n'.join(out); print(txt); open(os.path.join(B, 'results', 'tpl5', 'tpl5_truth.md'), 'w').write(txt + '\n')
