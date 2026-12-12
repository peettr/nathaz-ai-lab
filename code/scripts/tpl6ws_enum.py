"""L26.3 tpl6ws: warm-start (nested) re-enumeration (总控 #209a87dd, 12-08). Only the optimizer changes; model, BIC, data, seeds unchanged.
Per structure s (processed level by level in q = sum|V_k|):
  candidates = (a) the ORIGINAL 5-start result of tpl5_enum (deterministic: same data, same per-structure seed) -- its BIC is read from
  the original enum JSON; its exponents are recomputed with tpl5_enum.fit(...) only when needed (see c);
  (b) warm start: best (lowest final RSS) one-step subset t of s, its final exponents with 0 inserted for the added variable;
      the warm point itself is a candidate (its RSS equals RSS(t) exactly) and trf least_squares is run from it;
  (c) if the original value (a) beats the warm result, tpl5_enum.fit is re-run with the original seed/5 starts to recover its exponents
      (the recomputed value, not the JSON value, is used; mismatch recorded).
  final = best candidate actually computed. By construction RSS(s) <= RSS(t) for every one-step subset t -> nested invariant holds.
Output: same format as tpl5_enum (+ fields ws_stats, nest_viol). Usage:
  python tpl6ws_enum.py <orig_enum_json> <data_root> <out_json> [workers=8] [maxq=15]"""
import itertools, json, math, os, re, sys, time
from multiprocessing import Pool
import numpy as np
from scipy.optimize import least_squares
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tpl3_run as T, tpl5_enum as E
from common import load

G = {}


def init(L, Phi, y):
    G.update(L=L, Phi=Phi, y=y)


def res_fn(V):
    L, Phi, y = G['L'], G['Phi'], G['y']
    def res(p):
        C = E.design(L, Phi, V, p); P = np.linalg.lstsq(C, y, rcond=None)[0]; return C @ P - y
    return res


def work(a):
    code, x0, o_rss, seed = a
    V = [E.subsets(m) for m in code]; q = sum(len(v) for v in V); res = res_fn(V)
    if q == 0:
        r = res(np.zeros(0)); return code, float(r @ r), [], dict(rec=0, mis=0.0, warm_better=0, nf=0)
    x0 = np.array(x0, float); r0 = res(x0); best = (float(r0 @ r0), x0.copy()); nf = 0
    try:
        o = least_squares(res, x0, bounds=(-3, 3), method='trf', max_nfev=200 * (q + 1)); nf += 1
        rr = float(o.fun @ o.fun)
        if rr < best[0]: best = (rr, o.x)
    except Exception:
        pass
    st = dict(rec=0, mis=0.0, warm_better=int(best[0] < o_rss * (1 - 1e-9)), nf=nf)
    if o_rss < best[0] * (1 - 1e-9):                       # original 5-start optimum is better: recover its exponents
        rr, xx = E.fit(V, G['L'], G['Phi'], G['y'], E.N_STARTS, seed); st['rec'] = 1; st['mis'] = abs(rr - o_rss) / o_rss
        if xx is not None and rr < best[0]: best = (rr, np.asarray(xx))
    return code, best[0], best[1].tolist(), st


def main(orig, root, out, workers='8', maxq='15'):
    d0 = json.load(open(orig)); dd = re.sub(r'^/content/tpl[56]/', root.rstrip('/') + '/', d0['data_dir']); scheme = d0['scheme']
    df = load(os.path.join(dd, 'tpu_stats.csv'))
    if scheme == 'ALL22':
        tr, te = df, df.iloc[:0]
    else:
        from common import split
        tr, te = split(df, scheme)
    col = T.TCOL[d0['target']]; X = T.logs(tr, 'hr'); L = X[T.LV].values; Phi = np.c_[np.ones(len(X)), X[T.ANG].values]; y = tr[col].values
    n = len(y); assert n == d0['n'], (n, d0['n'])
    orss = {tuple(a[0]): n * math.exp((a[2] - a[1] * math.log(n)) / n) for a in d0['all']}
    seed = lambda c: int(''.join(map(str, c)), 8)
    pc = lambda c: sum(bin(m).count('1') for m in c)
    codes = list(itertools.product(range(8), repeat=5)); lev = {}
    for c in codes: lev.setdefault(pc(c), []).append(c)
    R, Xs, S = {}, {}, {}; t0 = time.time()
    with Pool(int(workers), initializer=init, initargs=(L, Phi, y)) as pool:
        for q in range(0, int(maxq) + 1):
            jobs = []
            for c in lev.get(q, []):
                x0 = []
                if q:
                    subs = []
                    for i in range(5):
                        for j in range(3):
                            if c[i] >> j & 1:
                                t = list(c); t[i] &= ~(1 << j); t = tuple(t)
                                off = sum(pc((c[m],)) for m in range(i)) + sum(1 for jj in range(j) if c[i] >> jj & 1)
                                subs.append((R[t], t, off))
                    _, t, off = min(subs); x0 = list(Xs[t]); x0.insert(off, 0.0)
                jobs.append((c, x0, orss[c], seed(c)))
            for c, r, x, st in pool.map(work, jobs, chunksize=8):
                R[c], Xs[c], S[c] = r, x, st
            print(f'level {q}: {len(jobs)} structs, {time.time() - t0:.0f} s', flush=True)
    secs = time.time() - t0; ln = math.log(n)
    bic = {c: n * math.log(R[c] / n) + (5 + pc(c)) * ln for c in R}
    viol = 0; worst = 0.0
    for c in R:
        for i in range(5):
            for j in range(3):
                if not c[i] >> j & 1:
                    s = list(c); s[i] |= 1 << j; s = tuple(s)
                    if s in bic:
                        e = bic[s] - bic[c] - ln; worst = max(worst, e); viol += e > 1e-6
    rows = sorted(R, key=lambda c: bic[c])
    Xt = T.logs(te, 'hr'); Lt = Xt[T.LV].values; Pt = np.c_[np.ones(len(Xt)), Xt[T.ANG].values]
    def detail(c):
        V = [E.subsets(m) for m in c]; p = np.array(Xs[c]); C = E.design(L, Phi, V, p); P = np.linalg.lstsq(C, y, rcond=None)[0]
        rt = float(np.sqrt(np.mean((E.design(Lt, Pt, V, p) @ P - te[col].values) ** 2))) if len(te) else float('nan')
        return dict(V=[[T.LV[j] for j in v] for v in V], k=5 + pc(c), bic=bic[c], rss=R[c], exponents=p.tolist(), scales=P.tolist(), rmse_test=rt)
    imp = [c for c in R if c in orss and R[c] < orss[c] * (1 - 1e-9)]
    ws = dict(n_rec=sum(S[c]['rec'] for c in S), rec_mismatch_max=max([S[c]['mis'] for c in S] + [0.0]),
              n_improved=len(imp), max_bic_drop=max([n * math.log(orss[c] / R[c]) for c in imp] + [0.0]),
              n_worse_than_orig=sum(1 for c in R if R[c] > orss[c] * (1 + 1e-7)))
    res = dict(data_dir=d0['data_dir'], target=d0['target'], scheme=scheme, n=n, n_struct=len(R), starts='orig5+warm', seconds=secs,
               workers=int(workers), orig_json=os.path.basename(orig), ws_stats=ws, nest_viol=dict(count=viol, worst=worst, tol=1e-6),
               top=[detail(c) for c in rows[:20]], all=[[list(c), 5 + pc(c), round(bic[c], 6)] for c in rows])
    json.dump(res, open(out, 'w'))
    print('done', len(R), 'structs', round(secs, 1), 's; best', res['top'][0]['V'], 'bic', round(bic[rows[0]], 3), 'viol', viol, 'ws', ws, flush=True)


if __name__ == '__main__':
    main(*sys.argv[1:6])
