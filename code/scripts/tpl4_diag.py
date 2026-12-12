"""L26.3 synthetic tuning: provenance for the diagnostic numbers in the tier conclusion (rc-review 5ed0830f).
Reads the 15 tier JSONs and the two synthetic datasets; the true-parameter predictions come from make_syn2.clean()
(TRUE constants, no refit). Reports per run: hall-of-fame size, V* present, min train MSE / sigma^2, best BIC, and the
best-validation entry's test RMSE; per tier the true-parameter RMSE / MSE / BIC on fit, val, train (fit+val) and test.
Usage: python tpl4_diag.py <L26.3 dir>"""
import glob, json, math, os, sys
import numpy as np
B = sys.argv[1]; sys.path.insert(0, os.path.join(B, 'scripts'))
from common import load, split, val_cases
src = open(os.path.join(B, 'scripts', 'make_syn2.py')).read().split('raw = pd.read_csv')[0]; ns = {}; exec(src, ns)
TRUE = json.dumps([['L2'], ['L1', 'L3'], ['L2'], ['L1'], ['L3']]); key = lambda V: json.dumps([sorted(v) for v in V])
out = ['# 合成调参定位诊断（程序生成：scripts/tpl4_diag.py）', '']
for tier, ddir, sig, pats in (('σ', 'tpl3/data_syn', 0.0466, ['results/tpl4/out_a/tpl4_p93_s*.json', 'results/tpl4/out_b/t2_tpl4_p31_s*.json']),
                              ('σ/2', 'tpl3/data_syn_half', 0.0233, ['results/tpl4/out_b/t3_tpl4_p31_s*.json'])):
    d = load(os.path.join(B, ddir, 'tpu_stats.csv')); tr, te = split(d, 'H1'); vc = val_cases(tr)
    fit, val = tr[~tr.case.isin(vc)], tr[tr.case.isin(vc)]; c = ns['clean']
    r = lambda df: float(np.sqrt(np.mean((c(df) - df.mean_f3_aw) ** 2)))
    n = len(tr); mse_tr = r(tr) ** 2; bic_true = n * math.log(mse_tr) + 11 * math.log(n)
    out += [f'## {tier}（生成 σ = {sig}）', '',
            f'- 真值参数（未重拟合）RMSE：fit {r(fit):.5f}（{len(fit)} 行）、val {r(val):.5f}（{len(val)} 行）、train {r(tr):.5f}（{n} 行）、H1 留出 {r(te):.5f}（{len(te)} 行）；留出 ÷ σ = {r(te) / sig:.3f}',
            f'- 真值参数 train MSE / σ² = {mse_tr / sig ** 2:.3f}；BIC(k=11) = {bic_true:.1f}', '',
            '| 运行 | 名人堂条数 | 含 V* | 最大复杂度 | 复杂度≥27 条数 | 最小 train MSE/σ² | 最小 BIC | BIC 优于真值的条数 | 验证最优条的留出 RMSE |', '|' + '---|' * 9]
    for pat in pats:
        for f in sorted(glob.glob(os.path.join(B, pat))):
            j = json.load(open(f)); h = [x for x in j['hof'] if 'parse_error' not in x]
            bics = [n * math.log(x['mse_train']) + x['n_consts'] * math.log(n) for x in h]
            bv = min(h, key=lambda x: x['rmse_val'])
            out.append(f"| {os.path.basename(f)[:-5]} | {len(h)} | {sum(key(x['canon']) == TRUE for x in h)} | {max(x['complexity'] for x in h)} | {sum(x['complexity'] >= 27 for x in h)} | "
                       f"{min(x['mse_train'] for x in h) / sig ** 2:.3f} | {min(bics):.1f} | {sum(b < bic_true for b in bics)} | {bv['rmse_test']:.4f} |")
    out.append('')
txt = '\n'.join(out); print(txt); open(os.path.join(B, 'results', 'tpl4', 'tpl4_diag.md'), 'w').write(txt + '\n')
