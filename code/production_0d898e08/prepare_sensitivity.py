"""Prepare a paired, floor-stratified subset; no solver or raw load access."""
import csv
import hashlib
import random
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
SOURCE = HERE.parent / 'frame_b0_269a1fff' / 'b0_frames_30.csv'
SOURCE_SHA = '28796950d74a9f8c370eb8bb973d6d46494c035d975039e5c8a68219ec51688c'
SEED = 269133


def select(rows):
    ordered = sorted(rows, key=lambda r: (int(r['floor_count']), r['geometry_id']))
    assert len(ordered) == len({r['geometry_id'] for r in ordered}) == 30
    groups = defaultdict(list)
    for i, row in enumerate(ordered):
        groups[i // 3].append(row)
    rng = random.Random(SEED)
    out = [dict(rng.choice(group), floor_rank_stratum=k+1) for k, group in sorted(groups.items())]
    assert len(out) == 10 and Counter(r['floor_rank_stratum'] for r in out) == dict.fromkeys(range(1,11), 1)
    return out


if __name__ == '__main__':
    assert hashlib.sha256(SOURCE.read_bytes()).hexdigest() == SOURCE_SHA
    with SOURCE.open(newline='') as f:
        rows = select(csv.DictReader(f))
    with (HERE / 'sensitivity_sample_candidate.csv').open('x', newline='') as f:
        w = csv.DictWriter(f, list(rows[0]))
        w.writeheader()
        w.writerows(rows)
