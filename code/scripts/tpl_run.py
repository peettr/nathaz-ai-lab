"""L26.3 出路 B: template-constrained PySR. Cp = a0(g) + a1(g)cos t + a2(g)sin t + a3(g)cos2t + a4(g)sin2t,
each a_k a free expression of the three geometry inputs g = (g1, g2, g3). All other settings as J3.
Frozen criteria: 06_Logs/L26.3/tpl/判据冻结_20261130.md.
Usage: python tpl_run.py <args.json> ds target scheme seed niter out_dir   (ds=hr: scheme H1|H2; ds=lr: scheme T48)"""
import json, os, re, sys, time
import numpy as np
import sympy as sp
from common import rmse

GEO = {'hr': ['xh', 'xr', 'xa'], 'lr': ['xh', 'xd', 'xp']}
ANG = ['c1', 's1', 'c2', 's2']
TCOL = {'mean_f1': 'mean_f1_aw', 'std_f1': 'std_f1_aw', 'mean_f3': 'mean_f3_aw', 'std_f3': 'std_f3_aw',
        'rw_mean': 'rw_mean', 'rw_std': 'rw_std'}
COMBINE = 'a0(g1, g2, g3) + a1(g1, g2, g3) * c1 + a2(g1, g2, g3) * s1 + a3(g1, g2, g3) * c2 + a4(g1, g2, g3) * s2'


def data(a, ds, scheme):
    if ds == 'hr':
        from common import load, split
        df = load(a['hr_stats']); tr, te = split(df, scheme)
    else:
        from lc_common import load_lr, split
        df = load_lr(a['lr_stats'], a['lr_coords']); tr, te, _ = split(df, 'lr', 48)
    return tr, te


def sub_exprs(eq_str):
    """Template equation string -> {name: sympy expr in g1,g2,g3}. '#k' is argument k of the sub-expression."""
    g1, g2, g3 = sp.symbols('g1 g2 g3'); loc = dict(g1=g1, g2=g2, g3=g3, square=lambda x: x ** 2, exp=sp.exp, cos=sp.cos)
    out = {}
    for name, body in re.findall(r'(a[0-4])\s*=\s*([^\n;╭├╰]+)', eq_str):
        body = body.strip().replace('#1', 'g1').replace('#2', 'g2').replace('#3', 'g3')
        out[name] = sp.sympify(body, locals=loc)
    if sorted(out) != ['a0', 'a1', 'a2', 'a3', 'a4']:
        raise RuntimeError(f'cannot parse template: {eq_str!r}')
    return out


def canon_sub(e):
    C = sp.Symbol('C'); e = sp.simplify(e)
    e = e.xreplace({x: C for x in e.atoms(sp.Float)})
    e = e.xreplace({x: C for x in e.atoms(sp.Rational) if x not in (sp.Integer(1), sp.Integer(-1), sp.Integer(2), sp.Rational(1, 2))})
    return sp.srepr(sp.simplify(e))


def main(argf, ds, tname, scheme, seed, niter, out):
    from pysr import PySRRegressor, TemplateExpressionSpec
    a = json.load(open(argf)); seed, niter = int(seed), int(niter); col = TCOL[tname]
    F = GEO[ds] + ANG; tr, te = data(a, ds, scheme)
    from common import val_cases
    vc = val_cases(tr); fit, val = tr[~tr.case.isin(vc)], tr[tr.case.isin(vc)]
    ren = lambda d: d[F].rename(columns=dict(zip(GEO[ds], ['g1', 'g2', 'g3'])))
    spec = TemplateExpressionSpec(expressions=['a0', 'a1', 'a2', 'a3', 'a4'],
                                  variable_names=['g1', 'g2', 'g3'] + ANG, combine=COMBINE)
    tag = f'tpl_{ds}_{tname}_{scheme}_s{seed}'; od = os.path.join(out, 'pysr_tmp', tag); os.makedirs(od, exist_ok=True)
    m = PySRRegressor(niterations=niter, binary_operators=['+', '-', '*', '/'], unary_operators=['square', 'exp', 'cos'],
                      nested_constraints={'exp': {'exp': 0}, 'cos': {'cos': 0}}, maxsize=30, random_state=seed,
                      parallelism='multithreading', deterministic=False, expression_spec=spec,
                      output_directory=od, progress=False, verbosity=0)
    t0 = time.time(); m.fit(ren(fit), fit[col].values); eqs = m.equations_
    rv = [rmse(m.predict(ren(val), index=i), val[col]) for i in range(len(eqs))]; best = min(rv)
    i = min([k for k in range(len(eqs)) if rv[k] <= 1.02 * best], key=lambda k: int(eqs.complexity[k]))
    eq = str(eqs.equation[i]); subs = sub_exprs(eq)
    if ds == 'hr':
        from common import physical_grid as pg
        g = pg(); lo, hi = (-2.0, 1.2) if tname.startswith('mean') else (0.0, 1.0)
    else:
        from lc_common import grid as lg
        g = lg('lr'); lo, hi = (-2.0, 1.2) if 'mean' in tname else (0.0, 1.0)
    v = np.asarray(m.predict(ren(g), index=i), dtype=float)
    plaus = bool(np.all(np.isfinite(v)) and v.min() >= lo and v.max() <= hi)
    res = dict(ds=ds, target=tname, scheme=scheme, seed=seed, niter=niter, seconds=time.time() - t0, equation=eq,
               complexity=int(eqs.complexity[i]), rmse_test=rmse(m.predict(ren(te), index=i), te[col]),
               n_consts=int(sum(len(e.atoms(sp.Float)) for e in subs.values())),
               canon=[canon_sub(subs[k]) for k in sorted(subs)],
               loose=[sorted(str(s) for s in subs[k].free_symbols) for k in sorted(subs)],
               plausible=plaus, grid=f'[{v.min():.3f}, {v.max():.3f}]')
    json.dump(res, open(os.path.join(out, f'{tag}.json'), 'w'), indent=1)
    print(tag, 'test', round(res['rmse_test'], 4), 'consts', res['n_consts'], eq.replace('\n', ' | '), flush=True)


if __name__ == '__main__':
    main(*sys.argv[1:8])
