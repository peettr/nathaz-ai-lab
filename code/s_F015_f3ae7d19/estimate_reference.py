"""Reference-only storage/runtime arithmetic, not a production forecast."""
import csv
import json
from pathlib import Path

root = Path(__file__).resolve().parent.parent
with (root / 'geometry_manifest.csv').open(newline='') as f:
    frames = [r for r in csv.DictReader(f) if r['family'] == 'frame']
assert len(frames) == 240
smoke = json.loads((root / 'frame_retry_9a5d06c5/1885225_result.json').read_text())
wind, eq = (smoke[k] for k in ('wind_nonlinear', 'EQ_nonlinear'))
assert smoke['geometry'] == 'F001' and smoke['status'] == 'completed'
assert wind['dt_s'] == eq['dt_s'] == .002
assert wind['steps'] == 300000 and eq['steps'] == 20000
floor_count = sum(int(r['floor_count']) for r in frames)
count_per_kind = len(frames) * 10
print(json.dumps(dict(scope='F001 reference arithmetic; no family or I/O timing',
                      geometry_count=len(frames), floor_count=floor_count,
                      cases_per_kind=count_per_kind, total_cases=2*count_per_kind,
                      seconds_per_case=dict(wind=wind['seconds_wall'],eq=eq['seconds_wall']),
                      extrapolated_solver_only_core_hours=count_per_kind*(wind['seconds_wall']+eq['seconds_wall'])/3600,
                      uncompressed_bytes_one_channel_per_floor_all_steps=4*10*floor_count*(wind['steps']+eq['steps']+2)), indent=2))
