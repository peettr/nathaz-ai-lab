"""L26.3 tpl6ws acceptance check (frozen appendix 判据冻结_tpl6_附录_热启动重算_20261208.md §2). Read-only on results/tpl6ws/*_ws.json.
Violation: one-step nested pair with BIC(sup) - BIC(sub) - ln n > 1e-5 (6-decimal BIC). Acceptance: total violations over 35 files == 0.
Also reports ws_stats per file. Usage: python tpl6ws_check.py <L26.3 dir>"""
import glob, json, math, os, sys
B = sys.argv[1]; TOL = 1e-5
fs = sorted(glob.glob(f'{B}/results/tpl6ws/*_ws.json'))
out = ['# tpl6ws 收敛验收（scripts/tpl6ws_check.py；冻结附录 §2）', '',
       '| 文件 | n | 结构数 | 一步嵌套违例 | 最大超出 | 改善结构数 | 最大 BIC 改善 | 取回数 | 取回最大相对差 | 比原值差 |', '|' + '---|' * 10]
tot = 0
for f in fs:
    d = json.load(open(f)); n = d['n']; ln = math.log(n); bic = {tuple(a[0]): a[2] for a in d['all']}
    v = 0; w = -1e9
    for c in bic:
        for i in range(5):
            for j in range(3):
                if not c[i] >> j & 1:
                    s = list(c); s[i] |= 1 << j; e = bic[tuple(s)] - bic[c] - ln; w = max(w, e); v += e > TOL
    tot += v; s = d['ws_stats']
    out.append(f"| {os.path.basename(f)} | {n} | {len(bic)} | {v} | {w:.2e} | {s['n_improved']} | {s['max_bic_drop']:.2f} | {s['n_rec']} | {s['rec_mismatch_max']:.1e} | {s['n_worse_than_orig']} |")
out += ['', f'文件数 {len(fs)}；违例总数 {tot}；验收（=0 且 35 份齐）：{"通过" if tot == 0 and len(fs) == 35 else "不通过"}']
txt = '\n'.join(out); print(txt); open(f'{B}/results/tpl6ws/tpl6ws_check.md', 'w').write(txt + '\n')
