"""L26.3 read-only invariant check (review dc8dbcf9, reviewer E): for any superset V_sup ⊇ V* (bitwise), the global optimum obeys
BIC(V_sup) <= BIC(V*) + (k_sup - 11) ln n. Count violations (> 1e-6) per enum file using the enum's own V* BIC
(and, for N22 f1 s2026, the refit V* BIC -2131.533 from tpl6b_refit_diag.md). Also all one-step nested pairs, and the
one-step supersets of the selected structure.
Usage: python tpl6_nestcheck.py <L26.3 dir>"""
import glob, json, math, os, sys
B = sys.argv[1]; T = (2, 5, 2, 1, 4); REFIT = {'enum_N22_f1_s2026.json': -2131.533}
sup = lambda a, b: all((x & y) == y for x, y in zip(a, b))
out = ['# 嵌套单调性不变量检查（scripts/tpl6_nestcheck.py，只读，不开计算）', '',
       '违例定义：BIC(超集) > BIC(子集) + (k超−k子)·ln n + 1e-6（全局最优下不可能出现，出现即说明超集欠优化）', '',
       '| 文件 | n | V* 超集违例数 /511 | 最大超出 | 该超集名次 | 一步嵌套对违例 / 总对数 | 选中结构的一步超集违例 / 个数 |', '|' + '---|' * 7]
tot = 0
for f in sorted(glob.glob(f'{B}/results/tpl5/enum_f*_s*.json')) + sorted(glob.glob(f'{B}/results/tpl6/enum_N*_s*.json')):
    d = json.load(open(f)); al = d['all']; n = d['n']; ln = math.log(n); nm = os.path.basename(f)
    bic = {tuple(a[0]): a[2] for a in al}; kk = {tuple(a[0]): a[1] for a in al}; rank = {tuple(a[0]): i + 1 for i, a in enumerate(al)}
    bs = REFIT.get(nm, bic[T])
    v = [(bic[c] - (bs + (kk[c] - 11) * ln), c) for c in bic if c != T and sup(c, T)]
    bad = [x for x in v if x[0] > 1e-6]; mx = max(bad) if bad else (0.0, None)
    pv = pt = 0
    for c in bic:
        for i in range(5):
            for j in range(3):
                if not c[i] >> j & 1:
                    s = list(c); s[i] |= 1 << j; pt += 1
                    if bic[tuple(s)] > bic[c] + ln + 1e-6: pv += 1
    sel = tuple(al[0][0]); dv = nd = 0
    for i in range(5):
        for j in range(3):
            if not sel[i] >> j & 1:
                s = list(sel); s[i] |= 1 << j; nd += 1
                if bic[tuple(s)] > bic[sel] + ln + 1e-6: dv += 1
    tot += bool(bad)
    out.append(f"| {nm} | {n} | {len(bad)} | {mx[0]:.1f} | {rank.get(mx[1], '—')} | {pv} / {pt} | {dv} / {nd} |")
out.append(f'\n有 V* 超集违例的文件：{tot} / 35')
txt = '\n'.join(out); print(txt); open(f'{B}/results/tpl6/tpl6_nestcheck.md', 'w').write(txt + '\n')
