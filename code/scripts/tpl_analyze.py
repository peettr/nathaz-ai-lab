"""Apply frozen criteria (06_Logs/L26.3/tpl/判据冻结_20261130.md). Usage: python tpl_analyze.py out_dir j3_baselines.json lc_base_sindy.json"""
import collections, glob, json, os, sys

def main(out, j3b, lcb):
    B3 = json.load(open(j3b)); BL = json.load(open(lcb)); R = collections.defaultdict(list)
    for f in glob.glob(os.path.join(out, 'tpl_*_s*.json')):
        r = json.load(open(f)); R[(r['ds'], r['target'], r['scheme'])].append(r)
    cells = [('hr', t, s) for t in ('mean_f1', 'std_f1', 'mean_f3', 'std_f3') for s in ('H1', 'H2')] + [('lr', t, 'T48') for t in ('rw_mean', 'rw_std')]
    L = ['| 库 | 目标 | 留出 | 最佳基线 RMSE(参数) | 模板 PySR 中位 RMSE / 比值 / 常数 | 不劣1.05 | 严格1.00 | 项数≤基线 | 量纲 | 同构最多(严格/宽松)/5 | 种子数 |', '|' + '---|' * 11]
    res = {}
    for ds, t, s in cells:
        b = B3[f'{t}_{s}'] if ds == 'hr' else BL[f'lr|{t}|48']['baseline']
        br, bn = b['best_rmse'], (b['best_nparams'] if ds == 'hr' else b['best_n'])
        runs = sorted(R[(ds, t, s)], key=lambda r: r['rmse_test'])
        if len(runs) < 5:
            L.append(f'| {ds} | {t} | {s} | 缺结果（{len(runs)}/5） |'); res[(ds, t, s)] = None; continue
        med = runs[2]
        g = collections.Counter(json.dumps(r['canon']) for r in runs).most_common(1)[0][1]
        gl = collections.Counter(json.dumps(r['loose']) for r in runs).most_common(1)[0][1]
        x = dict(nf=med['rmse_test'] <= 1.05 * br, strict=med['rmse_test'] <= br, nc=med['n_consts'] <= bn, pl=med['plausible'], S=g, Sl=gl)
        res[(ds, t, s)] = x; yn = lambda v: '是' if v else '否'
        L.append(f"| {ds} | {t} | {s} | {br:.4f}({bn}) | {med['rmse_test']:.4f} / {med['rmse_test']/br:.3f} / {med['n_consts']} | {yn(x['nf'])} | {yn(x['strict'])} | {yn(x['nc'])} | {yn(x['pl'])} | {g}/{gl} | {len(runs)} |")
    def passes(ds, t):
        ss = ('H1', 'H2') if ds == 'hr' else ('T48',)
        xs = [res[(ds, t, s)] for s in ss]
        if any(v is None for v in xs): return None
        return all(v['nf'] and v['nc'] and v['pl'] for v in xs) and xs[0]['S'] >= 3
    hr = {t: passes('hr', t) for t in ('mean_f1', 'std_f1', 'mean_f3', 'std_f3')}
    lr = {t: passes('lr', t) for t in ('rw_mean', 'rw_std')}
    L += ['', '高层（主判）：' + '，'.join(f'{t} {"通过" if v else ("缺" if v is None else "不通过")}' for t, v in hr.items())]
    if None in hr.values(): L.append('高层结果不全，不作主判')
    else:
        n = sum(hr.values()); stab = [res[('hr', t, 'H1')]['S'] for t in hr]
        L.append(f'高层通过 {n}/4 → ' + ('值得用' if n >= 2 else ('放弃（限模板配置）' if max(stab) <= 2 else '放弃（限模板配置；稳定性部分改善，见表）')))
    L.append('低层（并列报告）：' + '，'.join(f'{t} {"通过" if v else ("缺" if v is None else "不通过")}' for t, v in lr.items()))
    txt = '\n'.join(L); print(txt); open(os.path.join(out, 'tpl_verdict.md'), 'w').write(txt + '\n')

if __name__ == '__main__':
    main(*sys.argv[1:4])
