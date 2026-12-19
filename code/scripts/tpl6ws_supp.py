"""L26.3 tpl6ws supplementary report (read-only; frozen report items of tpl5 freeze §5 for the warm-start results):
per cell/seed: selected structure, second-place structure and k, dBIC, H1-holdout RMSE of the selected structure / generating sigma
(n/a for ALL22). Usage: python tpl6ws_supp.py <L26.3 dir>"""
import glob, json, os, re, sys
B = sys.argv[1]; SIG = 0.0466; NM = ['xh', 'xr', 'α']
vs = lambda c: '/'.join('{' + ','.join(NM[j] for j in range(3) if m >> j & 1) + '}' for m in c)
out = ['# tpl6ws 补充报告（scripts/tpl6ws_supp.py，只读；热启动结果的冻结报告项）', '',
       '| 格 | 种子 | 选中结构 | 第二名结构 | 第二名 k | ΔBIC | 选中结构留出 RMSE ÷ 生成 σ |', '|' + '---|' * 7]
def key(f):
    m = re.search(r'enum_(?:N(\d+)_)?f([\d.]+)_s(\d+)_ws', f); return (int(m.group(1) or 17), -float(m.group(2)), int(m.group(3)))
for f in sorted(glob.glob(f'{B}/results/tpl6ws/enum_*_ws.json'), key=key):
    N, fac, s = key(f); fac = -fac; d = json.load(open(f)); al = d['all']; rt = d['top'][0]['rmse_test']
    r = f'{rt / (SIG * fac):.3f}' if d['scheme'] != 'ALL22' else '—（全训练，无留出）'
    out.append(f'| N{N} {fac:g}σ | {s} | {vs(al[0][0])} | {vs(al[1][0])} | {al[1][1]} | {al[1][2] - al[0][2]:.3f} | {r} |')
txt = '\n'.join(out); print(txt); open(f'{B}/results/tpl6ws/tpl6ws_supp.md', 'w').write(txt + '\n')
