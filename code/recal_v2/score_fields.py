"""Three-field measurement, for CRC; no solver execution in readback mode."""
import json
import re
import sys
from pathlib import Path
import numpy as np

FIELDS = ('U', 'k', 'omega')
NUMBER = r'[-+]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][-+]?\d+)?'


def read_scalar(path, n):
    s = path.read_text()
    m = re.search(r'internalField\s+uniform\s+('+NUMBER+r')\s*;', s)
    if m:
        a = np.full(n, float(m[1]))
    else:
        m = re.search(r'internalField\s+nonuniform\s+List<scalar>\s+(\d+)\s*\(\s*(.*?)\s*\)\s*;', s, re.S)
        if m is None or int(m[1]) != n:
            raise ValueError(f'{path.name}: invalid scalar field count')
        words = m[2].split()
        if len(words) != n or any(re.fullmatch(NUMBER, w) is None for w in words):
            raise ValueError(f'{path.name}: invalid scalar field values')
        a = np.asarray(words, dtype=float)
    if not np.all(np.isfinite(a)):
        raise ValueError(f'{path.name}: nonfinite scalar field')
    return a


def relative_l2(calc, target):
    norm = np.linalg.norm(target)
    if calc.shape != target.shape or not np.all(np.isfinite(target)) or not norm > 0:
        raise ValueError('invalid field reference')
    return float(np.linalg.norm(calc-target)/norm)


def combine(errors, classify):
    assert tuple(errors) == FIELDS
    scores = {k: classify(errors[k]) for k in FIELDS}
    return dict(fields=scores, level=min(v['level'] for v in scores.values()),
                finest_pairs_in_asymptotic_band=all(p is not None and 1.5<=p<=2.5
                    for v in scores.values() for p in v['p_pairs'][-2:]))


def measure(case, final, centres, reference, read_vector):
    folder = case / str(final)
    truth = reference(centres[:,0],centres[:,2])
    if not np.allclose(truth['U'], reference.expected_U, rtol=1e-12, atol=1e-12):
        raise ValueError('analytic U provenance check failed')
    fields = dict(U=read_vector(folder/'U',len(centres)),
                  **{k: read_scalar(folder/k,len(centres)) for k in FIELDS[1:]})
    return {k: relative_l2(fields[k],truth[k]) for k in FIELDS}


def reference_factory(primitive, expected_U):
    def reference(x,z):
        u,w,k,o = [np.broadcast_to(items[0], x.shape) for items in primitive(x,z)]
        return dict(U=np.column_stack((u,np.zeros_like(u),w)), k=k, omega=o)
    reference.expected_U = expected_U
    return reference


def readback(root, arm, grade_module, primitive):
    errors = {f:[] for f in FIELDS}
    for n in grade_module.LEVELS:
        case = root/('cases' if arm=='direct' else 'scored')/f'n{n}'
        ref = root/'cases'/f'n{n}'
        info=json.loads((ref/'case_meta.json').read_text())
        s=(case/('t11DirectFoam.log' if arm=='direct' else 'simpleFoam.log')).read_text(errors='replace')
        if not re.search(r'^End\s*$',s,re.M):
            raise ValueError(f'n{n}: solver End missing')
        centres=grade_module.read_vector(case/'0'/'C',4*n*n)
        i=np.rint(n*centres[:,0]-.5).astype(int); j=np.rint(n*centres[:,2]-.5).astype(int)
        idx=i+4*n*j
        if np.any((i<0)|(i>=4*n)|(j<0)|(j>=n)) or len(set(idx))!=len(idx):
            raise ValueError('invalid mesh indexing')
        if not np.allclose(centres,np.load(ref/'truth_C.npy',allow_pickle=False)[idx],rtol=0,atol=1e-9):
            raise ValueError('mesh provenance check failed')
        reference=reference_factory(primitive,np.load(ref/'truth_U.npy',allow_pickle=False)[idx])
        row=measure(case,info['endTime'],centres,reference,grade_module.read_vector)
        for k in FIELDS: errors[k].append(row[k])
    return combine(errors,grade_module.classify)


if __name__=='__main__':
    from generate_mms import primitive
    import grade_T11
    roots=Path(sys.argv[1]); out={}
    for arm in ('ref','direct','no_cd','wzero'):
        root=roots/f'recal_v2_{arm}_20261130_01'
        try:
            code=(root/'run.exitcode').read_text().strip()
            out[arm]={'exitcode':code}
            if code=='0': out[arm].update(readback(root,arm,grade_T11,primitive()))
        except (OSError,ValueError,KeyError) as exc:
            out.setdefault(arm,{}).update(readback_error=str(exc))
    print(json.dumps(out,indent=2,allow_nan=False))
