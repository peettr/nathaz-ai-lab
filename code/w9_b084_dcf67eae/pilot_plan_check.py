"""Static size/accounting check only; no loads, solver, or output writes."""
import csv
import hashlib
import io
import json
from pathlib import Path

plan = Path(__file__).with_name('production_batches_plan.csv').read_bytes()
rows = list(csv.DictReader(io.StringIO(plan.decode('utf-8'))))
assert len(rows) == len({r['geometry_id'] for r in rows}) == 240
pilot = [r for r in rows if r['group'] == '0']
assert len(pilot) == 10
for r in rows:
    r['floors'] = int(r['floors'])
    r['raw_float32_bytes'] = int(r['raw_float32_bytes'])
    assert r['raw_float32_bytes'] == 4 * 10 * (2*r['floors'] + 1) * (12001 + 4001)
size = sum(r['raw_float32_bytes'] for r in pilot)
limit = 250_000_000
assert size < limit
print(json.dumps(dict(plan_sha256=hashlib.sha256(plan).hexdigest(), pilot=pilot,
                      wind_runs=100, earthquake_runs=100, response_bytes=size,
                      bytes_before_metadata_and_logs=limit-size), indent=2))
