"""Read CRC L-a solutions; never launch OpenFOAM here."""
import json
import math
import sys
from pathlib import Path
import numpy as np
from grade_T11_v2 import read_vector
from score_fields import read_scalar


def rms(x):
    return float(np.linalg.norm(x)/math.sqrt(len(x)))


def measure(case, n, steps):
    exact = np.load(case/'truth_U.npy', allow_pickle=False)
    centres = np.load(case/'truth_C.npy', allow_pickle=False)
    count = len(exact)
    actual = read_vector(case/'0/C', count)
    ix = np.rint(actual[:,0]*n-.5).astype(int)
    iz = np.rint(actual[:,2]*n-.5).astype(int)
    order = ix+4*n*iz
    assert np.all((0 <= ix)&(ix<4*n)&(0<=iz)&(iz<n))
    assert len(np.unique(order)) == count and np.allclose(actual,centres[order],rtol=0,atol=1e-9)
    def load(t):
        u = read_vector(case/str(t)/'U', count)
        p = read_scalar(case/str(t)/'p', count)
        return u, p-p.mean()
    u,p=load(steps); up,pp=load(steps//2)
    scale = rms(exact)
    return dict(nx=4*n,nz=n,e_U=rms(u-exact[order])/scale,e_p=rms(p)/scale**2,
                drift_U=rms(u-up)/scale,drift_p=rms(p-pp)/scale**2,bounding='not_applicable')


if __name__=='__main__':
    cases=Path(sys.argv[1]); smoke=sys.argv[2:] == ['smoke']
    out=[measure(cases/f'n{n}',n,30 if smoke else 6000) for n in ((16,) if smoke else (16,32,64,128))]
    pairs={f:[math.log2(a[f]/b[f]) if a[f]>0 and b[f]>0 else None for a,b in zip(out,out[1:])] for f in ('e_U','e_p')}
    stable=all(d['drift_U']<.01*d['e_U'] and d['drift_p']<.01*d['e_p'] for d in out)
    passed=not smoke and stable and all(p is not None and 1.5<=p<=2.5 for p in pairs['e_U'][-2:])
    print(json.dumps(dict(grids=out, adjacent_order=pairs, steady_drift_pass=stable, layer_pass=passed),indent=2,allow_nan=False))
