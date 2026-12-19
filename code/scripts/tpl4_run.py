"""L26.3 ③ follow-up (总控 #59a91b15): tune the method on the synthetic problem. Same as tpl3_run.py (imported, unchanged)
except: (a) `populations` is a CLI argument (PySR 2.7.2 default 31); (b) the whole hall of fame is saved per run
(complexity, val RMSE, train MSE, test RMSE, V_k, exponents, effective constants) so that selection rules can be applied
offline. The selected model under the original 1.02x-validation rule is stored exactly as in tpl3_run.
Usage: python tpl4_run.py <data_dir> seed populations out_dir   (ds=hr, target=mean_f3, scheme=H1, 3000 iterations)"""
import json, os, sys, time
import numpy as np
import sympy as sp
import tpl3_run as T


def main(dd, seed, pops, out):
    from pysr import PySRRegressor, TemplateExpressionSpec
    ds, tname, scheme, niter = 'hr', 'mean_f3', 'H1', 3000
    seed, pops = int(seed), int(pops); col = T.TCOL[tname]
    tr, te = T.data(dd, ds, scheme)
    from common import val_cases
    vc = val_cases(tr); fit, val = tr[~tr.case.isin(vc)], tr[tr.case.isin(vc)]
    spec = TemplateExpressionSpec(expressions=['b0', 'b1', 'b2', 'b3', 'b4'], variable_names=T.LV + T.ANG,
                                  parameters={'P': 5}, combine=T.COMBINE)
    tag = f'tpl4_p{pops}_s{seed}'; od = os.path.join(out, 'pysr_tmp', tag); os.makedirs(od, exist_ok=True)
    m = PySRRegressor(niterations=niter, populations=pops, binary_operators=['+', '*'], unary_operators=[],
                      complexity_of_variables=[2] * 7, constraints={'*': (1, 2)}, maxsize=30, random_state=seed,
                      parallelism='multithreading', deterministic=False, expression_spec=spec,
                      output_directory=od, progress=False, verbosity=0)
    t0 = time.time(); m.fit(T.logs(fit, ds), fit[col].values); eqs = m.equations_; secs = time.time() - t0
    hof = []
    for i in range(len(eqs)):
        eq = str(eqs.equation[i])
        try:
            b, P = T.parse(eq); p = [T.exponents(b[f'b{k}']) for k in range(5)]
        except Exception as e:            # recorded, entry excluded from selection
            hof.append(dict(i=i, complexity=int(eqs.complexity[i]), parse_error=str(e)[:200], equation=eq)); continue
        V = [[T.LV[j] for j in range(3) if abs(p[k][j]) > 1e-8] for k in range(5)]
        hof.append(dict(i=i, complexity=int(eqs.complexity[i]), canon=V, exponents=p, n_consts=int(sum(1 + len(x) for x in V)),
                        rmse_val=T.rmse(m.predict(T.logs(val, ds), index=i), val[col]),
                        mse_train=float(np.mean((np.asarray(m.predict(T.logs(tr, ds), index=i)) - tr[col].values) ** 2)),
                        rmse_test=T.rmse(m.predict(T.logs(te, ds), index=i), te[col]), equation=eq))
    ok = [h for h in hof if 'parse_error' not in h]; best = min(h['rmse_val'] for h in ok)
    sel = min([h for h in ok if h['rmse_val'] <= 1.02 * best], key=lambda h: h['complexity'])
    res = dict(ds=ds, target=tname, scheme=scheme, seed=seed, niter=niter, populations=pops, seconds=secs,
               n_train=len(tr), canon=sel['canon'], exponents=sel['exponents'], n_consts=sel['n_consts'],
               rmse_test=sel['rmse_test'], selected_i=sel['i'], hof=hof, data_dir=dd)
    json.dump(res, open(os.path.join(out, f'{tag}.json'), 'w'), indent=1)
    print(tag, 'test', round(sel['rmse_test'], 4), 'V', sel['canon'], 'hof', len(hof), 'sec', round(secs), flush=True)


if __name__ == '__main__':
    main(*sys.argv[1:5])
