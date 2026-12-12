#!/usr/bin/env python3
"""Freeze the framework-only B0 sample without inspecting solver outputs."""
import argparse
import csv
import hashlib
import random
from collections import Counter
from pathlib import Path

SEED = 269133
EXPECTED = '70ceb94d14a5c743517c0a8f94e1178414ad0b8eaa08da0b5c8a58bfc90bff3a'
QUOTAS = {('train', ''): 18, ('validation', ''): 3, ('iid_reference', ''): 3,
          ('geometry_holdout', 'floor_extrapolation'): 2,
          ('geometry_holdout', 'setback_extrapolation'): 2,
          ('geometry_holdout', 'combined_extrapolation'): 2}


def main():
    p = argparse.ArgumentParser()
    p.add_argument('manifest', type=Path)
    p.add_argument('output', type=Path)
    a = p.parse_args()
    if hashlib.sha256(a.manifest.read_bytes()).hexdigest() != EXPECTED:
        raise ValueError('frozen manifest checksum mismatch')
    with a.manifest.open(newline='') as f:
        rows = sorted((r for r in csv.DictReader(f) if r['family'] == 'frame'),
                      key=lambda r: r['geometry_id'])
    assert len(rows) == len({r['geometry_id'] for r in rows}) == 240
    # The frozen manifest stores a seed but no alpha value. Draw once per
    # geometry from that seed using a separate RNG stream, before sampling.
    for r in rows:
        x = random.Random(int(r['seed'])).uniform(0.3, 1.0)
        r['alpha'] = repr(x)
        r['alpha_band'] = 'elastic' if x >= 0.9 else 'moderate' if x >= 0.5 else 'strong'
    rng = random.Random(SEED)
    def stratum(r):
        return r['split'], r['holdout_subgroup']
    for attempt in range(1, 10001):
        chosen = [r for k, n in QUOTAS.items()
                  for r in rng.sample([r for r in rows if stratum(r) == k], n)]
        band = Counter(r['alpha_band'] for r in chosen)
        if all(band[k] >= 2 for k in ('elastic', 'moderate', 'strong')):
            break
    else:
        raise ValueError('no sample meeting alpha quotas; no relaxation applied')
    assert Counter(stratum(r) for r in chosen) == QUOTAS
    assert len(chosen) == len({r['geometry_id'] for r in chosen}) == 30
    with a.output.open('x', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(chosen[0]))
        w.writeheader()
        w.writerows(sorted(chosen, key=lambda r: r['geometry_id']))
    print(f'seed={SEED} draw={attempt} alpha={dict(band)}')
    print(hashlib.sha256(a.output.read_bytes()).hexdigest())


if __name__ == '__main__':
    main()
