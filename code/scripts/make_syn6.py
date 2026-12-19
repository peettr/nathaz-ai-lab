"""L26.3 tpl6 resolution curve: synthetic mean_f3 with extra synthetic geometries appended to the real 22-case table.
Real rows: identical to make_syn3 (same noise draw), so n_extra = 0 reproduces make_syn3 byte for byte.
Synthetic cases (fixed list, geometry seed 606, nested: the first n_extra are used): x_h ~ U[1, 4] (inside the H1 training
range; x_h = 5 stays the H1 holdout), x_r ~ U[1, 3], alpha alternating 1/4, 1/6 (the two TPU levels); angle set copied
from a randomly chosen real H1-training case. Noise for synthetic rows: separate stream default_rng(noise_seed + 10000).
Usage: python make_syn6.py tpu_stats.csv j10_out_dir out_csv n_extra noise_factor noise_seed"""
import glob, json, os, sys, tempfile
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import load, split
src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'make_syn3.py')).read().split('raw = pd.read_csv')[0]
ns = {}; exec(src, ns); clean = ns['clean']
NMAX = 51


def synth_cases(raw):
    tr, _ = split(load_raw(raw), 'H1'); real = sorted(tr.case.unique())
    g = np.random.default_rng(606); rows = []
    for i in range(NMAX):
        xh, xr = g.uniform(1, 4), g.uniform(1, 3); a = 0.25 if i % 2 == 0 else 1 / 6
        th = sorted(tr[tr.case == real[g.integers(len(real))]].theta.unique())
        rows += [dict(case=f'S{i:03d}', theta=int(t), B=0.1 * xr, D=0.1, H=0.1 * xh, alpha=a) for t in th]
    return pd.DataFrame(rows)


def load_raw(df):
    f = tempfile.NamedTemporaryFile('w', suffix='.csv', delete=False); df.to_csv(f.name, index=False); f.close()
    d = load(f.name); os.unlink(f.name); return d


def main(base, j10, out, n_extra, fac, seed):
    n_extra, fac, seed = int(n_extra), float(fac), int(seed)
    raw = pd.read_csv(base)
    sig = float(np.median([json.load(open(f))['rmse_test'] for f in glob.glob(f'{j10}/tpl_hr_mean_f3_H1_s*.json')]))
    d = load(base); y = clean(d) + np.random.default_rng(seed).normal(0, sig * fac, len(d))
    raw['mean_f3_aw'] = y
    if n_extra:
        S = synth_cases(raw); keep = sorted(S.case.unique())[:n_extra]; S = S[S.case.isin(keep)].reset_index(drop=True)
        ys = clean(load_raw(S)) + np.random.default_rng(seed + 10000).normal(0, sig * fac, len(S))
        S['mean_f3_aw'] = ys; raw = pd.concat([raw, S], ignore_index=True)
    raw.to_csv(out, index=False)
    tr, te = split(load(out), 'H1')
    print('rows', len(raw), 'train cases', tr.case.nunique(), 'train rows', len(tr), 'test rows', len(te), 'sigma', round(sig * fac, 4))


if __name__ == '__main__':
    main(*sys.argv[1:7])
