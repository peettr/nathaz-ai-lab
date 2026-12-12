"""L26.3 ③ power-law template PySR (总控 #ebe01c4a, 12-01).
Cp = sum_k a_k(g) * phi_k(theta), phi = (1, cos t, sin t, cos 2t, sin 2t),
a_k = P_k * exp(b_k(L1, L2, L3)), L = log-geometry (same transforms as the power-law baseline),
b_k restricted to linear forms: operators {+, *}, '*' left side must be a constant, right side a constant or one variable
(complexity_of_variables = 2, constraint '*': (1, 2)). Hence a_k = C_k * prod_i x_i^{p_ik}.
Everything else as J10 (3000 iterations, maxsize 30, validation-based model selection, seeds).
Frozen criteria: 06_Logs/L26.3/tpl3/判据冻结_20261201.md.
Usage: python tpl3_run.py <data_dir> ds target scheme seed niter out_dir   (ds=hr: H1|H2; ds=lr: T48)
data_dir holds tpu_stats.csv (hr) and lr_table.csv (lr, built by build_lr_table.py from the dev group only)."""
import json, os, re, sys, time
import numpy as np
import pandas as pd
import sympy as sp

ANG = ['c1', 's1', 'c2', 's2']
LV = ['L1', 'L2', 'L3']
TCOL = {'mean_f1': 'mean_f1_aw', 'std_f1': 'std_f1_aw', 'mean_f3': 'mean_f3_aw', 'std_f3': 'std_f3_aw',
        'rw_mean': 'rw_mean', 'rw_std': 'rw_std'}
COMBINE = ('P[1] * exp(b0(L1, L2, L3)) + P[2] * exp(b1(L1, L2, L3)) * c1 + P[3] * exp(b2(L1, L2, L3)) * s1'
           ' + P[4] * exp(b3(L1, L2, L3)) * c2 + P[5] * exp(b4(L1, L2, L3)) * s2')


def rmse(a, b):
    return float(np.sqrt(np.mean((np.asarray(a, float) - np.asarray(b, float)) ** 2)))


def logs(df, ds):
    if ds == 'hr':
        L = np.c_[np.log(df.xh), np.log(df.xr), np.log(df.xa / 0.2)]
    else:
        L = np.c_[np.log(df.xh), np.log(df.xd), np.log(1 + df.xp)]
    return pd.DataFrame(np.c_[L, df[ANG].values], columns=LV + ANG)


def data(dd, ds, scheme):
    if ds == 'hr':
        from common import load, split
        tr, te = split(load(os.path.join(dd, 'tpu_stats.csv')), scheme)
    else:
        from lc_common import split
        tr, te, _ = split(pd.read_csv(os.path.join(dd, 'lr_table.csv')), 'lr', 48)
    return tr, te


def grid(ds):
    if ds == 'hr':
        from common import physical_grid
        return physical_grid()
    from lc_common import grid as lg
    return lg('lr')


def parse(eq):
    """Template string -> (dict b_k sympy linear in L1..L3, list P). Raises if unparseable."""
    L1, L2, L3 = sp.symbols('L1 L2 L3'); loc = dict(L1=L1, L2=L2, L3=L3)
    b = {}
    for name, body in re.findall(r'(b[0-4])\s*=\s*([^\n;╭├╰]+)', eq):
        body = body.strip().replace('#1', 'L1').replace('#2', 'L2').replace('#3', 'L3')
        b[name] = sp.expand(sp.sympify(body, locals=loc))
    m = re.search(r'P\s*=\s*\[([^\]]+)\]', eq)
    if sorted(b) != ['b0', 'b1', 'b2', 'b3', 'b4'] or not m:
        raise RuntimeError(f'cannot parse template: {eq!r}')
    P = [float(x) for x in re.split(r'[,\s]+', m.group(1).strip()) if x]
    if len(P) != 5:
        raise RuntimeError(f'bad P: {eq!r}')
    return b, P


def exponents(e):
    L = sp.symbols('L1 L2 L3')
    poly = sp.Poly(e, *L)
    if poly.total_degree() > 1:
        raise RuntimeError(f'non-linear b_k (outside power-law family): {e}')
    return [float(poly.coeff_monomial(x)) for x in L]


def main(dd, ds, tname, scheme, seed, niter, out):
    from pysr import PySRRegressor, TemplateExpressionSpec
    seed, niter = int(seed), int(niter); col = TCOL[tname]
    tr, te = data(dd, ds, scheme)
    from common import val_cases
    vc = val_cases(tr); fit, val = tr[~tr.case.isin(vc)], tr[tr.case.isin(vc)]
    spec = TemplateExpressionSpec(expressions=['b0', 'b1', 'b2', 'b3', 'b4'], variable_names=LV + ANG,
                                  parameters={'P': 5}, combine=COMBINE)
    tag = f'tpl3_{ds}_{tname}_{scheme}_s{seed}'; od = os.path.join(out, 'pysr_tmp', tag); os.makedirs(od, exist_ok=True)
    m = PySRRegressor(niterations=niter, binary_operators=['+', '*'], unary_operators=[],
                      complexity_of_variables=[2] * 7, constraints={'*': (1, 2)}, maxsize=30, random_state=seed,
                      parallelism='multithreading', deterministic=False, expression_spec=spec,
                      output_directory=od, progress=False, verbosity=0)
    t0 = time.time(); m.fit(logs(fit, ds), fit[col].values); eqs = m.equations_
    rv = [rmse(m.predict(logs(val, ds), index=i), val[col]) for i in range(len(eqs))]; best = min(rv)
    i = min([k for k in range(len(eqs)) if rv[k] <= 1.02 * best], key=lambda k: int(eqs.complexity[k]))
    eq = str(eqs.equation[i]); b, P = parse(eq)
    p = [exponents(b[f'b{k}']) for k in range(5)]
    V = [[LV[j] for j in range(3) if abs(p[k][j]) > 1e-8] for k in range(5)]
    # parse check: rebuild prediction from parsed form and compare to PySR's own prediction on the fit set
    X = logs(fit, ds); C0 = [float(b[f'b{k}'].subs({s: 0 for s in sp.symbols('L1 L2 L3')})) for k in range(5)]
    phi = [np.ones(len(X)), X.c1.values, X.s1.values, X.c2.values, X.s2.values]
    rec = sum(P[k] * np.exp(C0[k] + X[LV].values @ np.array(p[k])) * phi[k] for k in range(5))
    pck = float(np.max(np.abs(rec - np.asarray(m.predict(X, index=i)))))
    g = grid(ds); lo, hi = (-2.0, 1.2) if 'mean' in tname else (0.0, 1.0)
    v = np.asarray(m.predict(logs(g, ds), index=i), dtype=float)
    plaus = bool(np.all(np.isfinite(v)) and v.min() >= lo and v.max() <= hi)
    res = dict(ds=ds, target=tname, scheme=scheme, seed=seed, niter=niter, seconds=time.time() - t0, equation=eq,
               complexity=int(eqs.complexity[i]), rmse_test=rmse(m.predict(logs(te, ds), index=i), te[col]),
               n_consts=int(sum(1 + len(x) for x in V)),       # effective: scale C_k + one exponent per variable used
               canon=V, loose=V, exponents=p, scale=[P[k] * float(np.exp(C0[k])) for k in range(5)],
               parse_check=pck, plausible=plaus, grid=f'[{v.min():.3f}, {v.max():.3f}]')
    json.dump(res, open(os.path.join(out, f'{tag}.json'), 'w'), indent=1)
    print(tag, 'test', round(res['rmse_test'], 4), 'consts', res['n_consts'], 'V', V, 'pck', f'{pck:.1e}', flush=True)


if __name__ == '__main__':
    main(*sys.argv[1:8])
