#!/usr/bin/env python3
"""Read-only smoke input audit; no solver or time-history generation."""
import argparse
import csv
import hashlib
import json
import math
from pathlib import Path

MANIFEST_SHA = '70ceb94d14a5c743517c0a8f94e1178414ad0b8eaa08da0b5c8a58bfc90bff3a'
WIND_SHA = '2f8bf5fbe9b7e149a42bbb8e6a7f08e54a55e6a224b333b8852944b357ba4172'


def digest(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--manifest', type=Path, required=True)
    p.add_argument('--wind', type=Path, required=True)
    args = p.parse_args()
    if digest(args.manifest) != MANIFEST_SHA or digest(args.wind) != WIND_SHA:
        p.error('source SHA-256 mismatch')
    with args.manifest.open(newline='') as f:
        rows = [r for r in csv.DictReader(f) if r['geometry_id'] == 'F001']
    if len(rows) != 1 or (rows[0]['family'], rows[0]['floor_count'], rows[0]['bay_count'], rows[0]['irregularity']) != ('frame', '5', '1', 'regular'):
        p.error('frozen F001 definition mismatch')
    with args.wind.open(newline='') as f:
        rows = csv.DictReader(f)
        columns = [f'L{i}_Fx_N' for i in range(1, 11)]
        if not set(columns + ['time']).issubset(rows.fieldnames or []):
            p.error('missing along-wind force/time channels')
        count = 0
        for i, r in enumerate(rows):
            if not math.isclose(float(r['time']), i / 500, rel_tol=0, abs_tol=1e-9):
                p.error(f'unexpected sample clock at row {i+2}')
            if not all(math.isfinite(float(r[k])) for k in columns):
                p.error(f'nonfinite along-wind load at row {i+2}')
            count += 1
    if count != 60000:
        p.error('unexpected sample count')
    print(json.dumps({'geometry': 'F001', 'wind_sha256': WIND_SHA, 'model_scale_rows': count,
                      'last_model_time_s': (count - 1) / 500,
                      'wind_solver_input_ready': False,
                      'earthquake_solver_input_ready': False}))


if __name__ == '__main__':
    main()
