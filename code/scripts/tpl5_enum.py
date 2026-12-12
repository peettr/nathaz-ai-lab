"""L26.3 tpl5: exhaustive structure enumeration + BIC (总控 12-08, #09466f77). Replaces PySR's random search.
Model (same family as the ③ power-law template): Cp = sum_k P_k * exp(sum_{i in V_k} p_ki * L_i) * phi_k,
phi = (1, cos t, sin t, cos 2t, sin 2t); L = log-geometry (tpl3_run.logs: hr -> ln x_h, ln x_r, ln(alpha/0.2)).
Structure = (V_0..V_4), each V_k a subset of {L1, L2, L3}: 8^5 = 32768 structures.
Fit per structure: variable projection -- for given exponents p the scales P are linear (least squares); exponents are
optimised by scipy least_squares (trf, bounds [-3, 3]) from N_STARTS starts (start 0 = all zeros; others uniform(-1, 1)
from a seed fixed per structure). The best RSS over starts is kept.
BIC = n ln(RSS/n) + k ln n, k = 5 + sum|V_k| (= the effective-constant count used throughout L26.3), n = training rows.
Usage: python tpl5_enum.py <data_dir> <target> <scheme> <out_json> [n_struct=all] [workers=8] [starts=5]
"""
import itertools, json, math, os, sys, time
from multiprocessing import Pool
import numpy as np
from scipy.optimize import least_squares

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tpl3_run as T

N_STARTS = 5
G = {}


def subsets(m):
    return [j for j in range(3) if m >> j & 1]


def design(L, Phi, V, p):
    cols, o = [], 0
    for k in range(5):
        idx = V[k]; e = L[:, idx] @ p[o:o + len(idx)] if idx else 0.0; o += len(idx)
        cols.append(np.exp(e) * Phi[:, k])
    return np.stack(cols, 1)


def fit(V, L, Phi, y, starts, seed):
    q = sum(len(v) for v in V)
    def res(p):
        C = design(L, Phi, V, p); P = np.linalg.lstsq(C, y, rcond=None)[0]; return C @ P - y
    if q == 0:
        r = res(np.zeros(0)); return float(r @ r), np.zeros(0)
    rng = np.random.default_rng(seed); best = (np.inf, None)
    for s in range(starts):
        p0 = np.zeros(q) if s == 0 else rng.uniform(-1, 1, q)
        try:
            o = least_squares(res, p0, bounds=(-3, 3), method='trf', max_nfev=200 * (q + 1))
            rss = float(o.fun @ o.fun)
            if rss < best[0]: best = (rss, o.x)
        except Exception:
            continue
    return best


def work(code):
    L, Phi, y, starts = G['L'], G['Phi'], G['y'], G['starts']
    V = [subsets(m) for m in code]
    rss, p = fit(V, L, Phi, y, starts, seed=int(''.join(map(str, code)), 8))
    n = len(y); k = 5 + sum(len(v) for v in V)
    return code, rss, k, n * math.log(rss / n) + k * math.log(n), (None if p is None else p.tolist())


def init(L, Phi, y, starts):
    G.update(L=L, Phi=Phi, y=y, starts=starts)


def main(dd, target, scheme, out, n_struct='all', workers='8', starts=str(N_STARTS)):
    tr, te = T.data(dd, 'hr', scheme); col = T.TCOL[target]
    X = T.logs(tr, 'hr'); L = X[T.LV].values; Phi = np.c_[np.ones(len(X)), X[T.ANG].values]; y = tr[col].values
    codes = list(itertools.product(range(8), repeat=5))
    if n_struct != 'all':
        codes = [codes[i] for i in sorted(np.random.default_rng(0).choice(len(codes), int(n_struct), replace=False))]
    t0 = time.time()
    with Pool(int(workers), initializer=init, initargs=(L, Phi, y, int(starts))) as pool:
        rows = pool.map(work, codes, chunksize=16)
    secs = time.time() - t0
    rows.sort(key=lambda r: r[3])
    Xt = T.logs(te, 'hr'); Lt = Xt[T.LV].values; Pt = np.c_[np.ones(len(Xt)), Xt[T.ANG].values]
    def detail(r):
        code, rss, k, b, p = r; V = [subsets(m) for m in code]; p = np.array(p or [])
        C = design(L, Phi, V, p); P = np.linalg.lstsq(C, y, rcond=None)[0]
        rt = float(np.sqrt(np.mean((design(Lt, Pt, V, p) @ P - te[col].values) ** 2)))
        return dict(V=[[T.LV[j] for j in v] for v in V], k=k, bic=b, rss=rss, exponents=p.tolist(), scales=P.tolist(), rmse_test=rt)
    res = dict(data_dir=dd, target=target, scheme=scheme, n=len(y), n_struct=len(codes), starts=int(starts), seconds=secs,
               workers=int(workers), top=[detail(r) for r in rows[:20]],
               all=[[list(r[0]), r[2], round(r[3], 6)] for r in rows])
    json.dump(res, open(out, 'w'))
    print('done', len(codes), 'structs', round(secs, 1), 's; best', res['top'][0]['V'], 'bic', round(rows[0][3], 3), flush=True)


if __name__ == '__main__':
    main(*sys.argv[1:8])
