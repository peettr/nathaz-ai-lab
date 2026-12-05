#!/usr/bin/env python3
"""L-b postprocessing gate for per-grid errors and measured bounding counters."""
import argparse
import json
import math
from pathlib import Path


def evaluate(rows):
    if [r['nz'] for r in rows] != [16, 32, 64, 128]:
        raise ValueError('expected exactly four distinct grids, coarse to fine')
    out = {}
    for field in ('k', 'omega'):
        err = [r[field]['error'] for r in rows]
        drift = [r[field]['late_drift'] for r in rows]
        if any(not math.isfinite(x) or x <= 0 for x in err):
            raise ValueError(f'{field}: invalid error or undefined order')
        if any(not math.isfinite(x) or x < 0 for x in drift):
            raise ValueError(f'{field}: invalid late drift')
        order = [math.log2(a/b) for a,b in zip(err,err[1:])]
        counts = [r[field]['final_modified'] for r in rows]
        totals = [r[field]['cells'] for r in rows]
        for nz,n,c in zip((16,32,64,128),totals,counts):
            if type(n) is not int or n != 4*nz*nz or (c is not None and (type(c) is not int or not 0 <= c <= n)):
                raise ValueError(f'{field}: invalid grid or bounding count')
        drift_ok = all(d < .01*e for d,e in zip(drift,err))
        order_ok = all(1.5 <= p <= 2.5 for p in order[-2:])
        out[field] = dict(errors=err, finest_error=err[-1], adjacent_orders=order,
                          late_drift=drift, drift_ok=drift_ok, order_ok=order_ok,
                          final_modified=counts, cells=totals,
                          final_modified_fractions=[None if c is None else c/n for c,n in zip(counts,totals)],
                          passes=drift_ok and order_ok and all(c == 0 for c in counts))
    return dict(fields=out, layer_pass=all(r['passes'] for r in out.values()))


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('input', type=Path)
    a = p.parse_args()
    print(json.dumps(evaluate(json.loads(a.input.read_text())), indent=2, allow_nan=False))
