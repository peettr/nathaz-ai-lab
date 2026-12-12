#!/usr/bin/env python3
"""Analytic sampled SST audit; stdout only, no solver or field writes."""
import hashlib
import json
from pathlib import Path
import numpy as np

p = Path('/groups/kareem/[用户]/L22_6/L22_6_T11_private/layered/lb0_active_term_split_20261201_02/analytic_terms.py')
sha = '3361f1a2d7a02775bcdc28df6028ec057f0a2eabbe492d2627253df6a5001d71'


def summarize(a):
    a = np.asarray(a)
    assert np.all(np.isfinite(a))
    return dict(min=float(a.min()), max=float(a.max()), median=float(np.median(a)),
                negative=float(np.mean(a < 0)), zero=float(np.mean(a == 0)), positive=float(np.mean(a > 0)))


def grid(n, edge=False):
    shift = 0 if edge else .5
    return np.meshgrid((np.arange(4*n+int(edge))+shift)/n, (np.arange(n+int(edge))+shift)/n)


def run():
    raw = p.read_bytes()
    assert hashlib.sha256(raw).hexdigest() == sha
    ns = {'__name__': 'analytic_terms'}
    exec(compile(raw, str(p), 'exec'), ns)
    primitive = ns['primitive']()
    nu = ns['NU']

    def evaluate(grid_and_fields, q, compact=False):
        (x, z), (u, w, k, o) = grid_and_fields
        us, ks, os, floor = q
        u, w, k, o = ([s*v for v in f] for s,f in zip((us, us, ks, os), (u,w,k,o)))
        o[0] = o[0] + floor
        ns['primitive'] = lambda: lambda *_: (u,w,k,o)
        S2 = 2*u[1]**2 + 2*w[2]**2 + (u[2]+w[1])**2
        S = np.sqrt(S2)
        y = np.maximum(z, 1e-12)
        O, K = o[0], k[0]
        A = np.sqrt(K)/(.09*O*y)
        B = 500*nu/(y*y*O)
        F2 = np.tanh(np.minimum(np.maximum(2*A,B),100)**2)
        R = .31*O/(F2*S)
        if compact and float(np.min(R)) < 1.25:
            return None
        M = np.maximum(.31*O,F2*S)
        # Match the generator and actual OF10 production cap; no dilatation for this analytic field.
        ck = .09*O - np.minimum(.31*S2/M, .9*O)
        full = ns['evaluate'](x,z)
        cd = (1-full['F1'])*full['CD']
        betaO = (.0828+(.075-.0828)*full['F1'])*O
        # Signed frozen-coefficient reaction; SuSp keeps negative sink on RHS, not on the implicit diagonal.
        raw_cd_diagonal = -cd/O
        co = betaO + raw_cd_diagonal
        co_diag = betaO + np.maximum(raw_cd_diagonal,0.)
        # Distinct diagnostic: local scalar derivative of capped production, freezing F1 and F2.
        gamma = .44+(5/9-.44)*full['F1']
        cap = (.9/.31)*O*M
        dcap = np.where(.31*O >= F2*S, 2*.9*O, (.9/.31)*M)
        dprod = np.where(cap < S2, gamma*dcap, 0.)
        cdfrac = float(np.linalg.norm(cd.ravel())/np.linalg.norm(full['Somega'].ravel()))
        if compact:
            return dict(parameters=list(q), R_min=float(R.min()), cd_fraction=cdfrac, ck_min=float(ck.min()), co_min=float(co.min()))
        return dict(parameters=list(q), shape=list(x.shape), R=summarize(R), k=summarize(K), omega=summarize(O), strain=summarize(S), F2=summarize(F2), F1=summarize(full['F1']), cd_fraction=cdfrac, k_uncapped=summarize(.09*O-.31*S2/M), k_net=summarize(ck), omega_signed_lagged=summarize(co), omega_implicit_diagonal=summarize(co_diag), omega_cap_production_derivative=summarize(dprod), omega_frozen_blend_local_derivative=summarize(2*betaO+raw_cd_diagonal-dprod), k_production_cap_fraction=float(np.mean(.31*S2/M>.9*O)), omega_production_cap_fraction=float(np.mean(cap<S2)), max_div_velocity=float(np.max(np.abs(full['div']))))

    def load_grid(n, edge=False):
        xz = grid(n,edge)
        return xz,primitive(*xz)

    coarse = load_grid(16)
    fine = load_grid(128)
    edges = load_grid(128,True)
    baseline = [evaluate(g,(1.,1.,1.,0.)) for g in (fine,edges)]
    rows = []
    for u in (.01,.02,.04,.06,.08,.10,.15,.20,.30):
        for k in (.04,.10,.25,.50,1.,1.5):
            for o in (.25,.40,.65,1.,1.3):
                for f in (0.,.02,.05,.10):
                    r = evaluate(coarse,(u,k,o,f),True)
                    if r is not None:
                        rows.append(r)
    good = [r for r in rows if r['ck_min']>0 and r['co_min']>0 and r['cd_fraction']>=.10]
    # Prefer higher velocity and angular-frequency floor among sample-gate successes.
    good.sort(key=lambda r:(min(r['R_min']/1.25, r['cd_fraction']/.10),r['parameters'][0]),reverse=True)
    finalists = []
    for r in good[:12]:
        e = [evaluate(g,r['parameters']) for g in (fine,edges)]
        gate = all(t['R']['min']>=1.25 and t['k_net']['min']>0 and t['omega_signed_lagged']['min']>0 and t['cd_fraction']>=.10 for t in e)
        finalists.append(dict(gate=gate, centers=e[0], including_boundary=e[1]))
    near = sorted([r for r in rows if r['ck_min']>0 and r['co_min']>0],key=lambda r:r['cd_fraction'],reverse=True)[:5]
    print(json.dumps(dict(generator_sha256=sha,fields_order=['U_W_factor','k_factor','omega_factor','constant_added_to_omega'], baseline=baseline, candidates_total=9*6*5*4, coarse_R_pass=len(rows), coarse_all_pass=len(good), best_cd_with_positive_reaction=near, finalists=finalists),indent=2,allow_nan=False))


if __name__ == '__main__':
    run()
