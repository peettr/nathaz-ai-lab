"""Read back Colab G0 evidence and re-evaluate the frozen gate from CSVs.
Does not create a result file or infer missing data. Run with attempt directory.
"""
import csv
import hashlib
import json
import math
import re
import statistics as st
import sys
from pathlib import Path

CASES = {'2022wp16': '2022091300', '2024wp11': '2024082200', '2025wp01': '2025061100'}
EXPECTED = {(sid, launch, h) for sid, launch in CASES.items() for h in range(0, 169, 6)}
FIELDS = ('abs_slp_hpa', 'abs_wind_ms', 'center_dlat_deg', 'center_dlon_deg',
          'grid_max_dlat_deg', 'grid_max_dlon_deg', 'rmse_slp_hpa', 'rmse_u10_ms',
          'rmse_v10_ms', 'rmse_t2m_k')
ROUNDS = ('base_24plus6_bilinear', 'r1_all6_bilinear', 'r2_all6_nearest',
          'base_24plus6_native_tracker', 'r1_all6_native_tracker')


def same(x, y):
    return math.isclose(x, y, rel_tol=1e-10, abs_tol=1e-10)


def digest(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def audit(root):
    runtime = json.loads((root / 'runtime.json').read_text())
    marker = root / 'exitcode'
    remote = int(marker.read_text()) if marker.is_file() else None
    worker_path = root / 'metrics.json'
    worker = json.loads(worker_path.read_text()) if worker_path.is_file() else {}
    result = {}
    for name in ROUNDS:
        p = root / (name + '.csv')
        if not p.is_file():
            assert name not in worker, name
            continue
        keys = set()
        rows = []
        with p.open(newline='') as f:
            for r in csv.DictReader(f):
                key = r['typhoon'], r['init_utc'], int(r['lead_h'])
                assert key in EXPECTED and key not in keys and r['round'] == name, key
                keys.add(key)
                assert re.fullmatch('[0-9a-f]{64}', r['author_sha256'])
                a = {k: float(r[k]) for k in FIELDS}
                assert all(math.isfinite(v) for v in a.values())
                for out, ref, k in [('pangu_min_slp_hpa', 'author_min_slp_hpa', 'abs_slp_hpa'),
                                    ('pangu_max_wind_ms', 'author_max_wind_ms', 'abs_wind_ms')]:
                    assert same(a[k], abs(float(r[out]) - float(r[ref]))), (key, k)
                rows.append(a)
        pooled = {}
        for k in FIELDS:
            x = [r[k] for r in rows]
            pooled[k] = dict(median_abs=st.median(map(abs, x)), maximum_abs=max(map(abs, x)),
                             rms=math.sqrt(st.mean(v*v for v in x)))
        passed = (pooled['abs_slp_hpa']['median_abs'] <= 1 and
                  pooled['abs_wind_ms']['median_abs'] <= 1) if keys == EXPECTED else None
        if name in worker:
            w = worker[name]['pooled']
            assert w['n'] == len(keys) and w['passed'] is passed
            assert all(same(v, w[k][stat]) for k in pooled for stat,v in pooled[k].items())
        elif passed is not None and remote == 0:
            raise RuntimeError(f'Success marker but no metrics for {name}')
        result[name] = dict(n=len(keys), passed=passed, pooled=pooled, csv_sha256=digest(p))
    prov = root / 'provenance.json'
    provenance = json.loads(prov.read_text()) if prov.is_file() else None
    return dict(runtime=runtime, remote_exitcode=remote, rounds=result, provenance=provenance)


if __name__ == '__main__':
    print(json.dumps(audit(Path(sys.argv[1])), indent=2, ensure_ascii=False, allow_nan=False))
