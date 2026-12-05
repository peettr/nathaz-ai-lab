#!/usr/bin/env python3
"""Aggregate immutable CRC grader JSON copies; no solver computation."""
import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
INPUT = ROOT / 'calibration_20261130'
OUTPUT = ROOT / 'calibration_20261130.csv'
ARMS = [('fvModel_ref', 'ref', '1845519'),
        ('omit_CD', 'no_cd', '1845525'),
        ('W_zero', 'wzero', '1845527')]
assert not OUTPUT.exists(), f'Will not overwrite {OUTPUT}'
rows = []
for name, slug, job in ARMS:
    data = json.loads((INPUT / (slug + '_grade.json')).read_text())
    assert data['status'] == 'scored' and len(data['e_L2']) == 4
    rows.append({'arm': name, 'job_id': job, 'status': data['status'],
                 'p_four_grid': data['p'], 'p_adjacent': json.dumps(data['p_pairs']),
                 'e_L2_four_grid': json.dumps(data['e_L2']),
                 'e_L2_finest': data['e_L2_finest'], 'level': data['level'],
                 'source_json': str(INPUT / (slug + '_grade.json'))})
with OUTPUT.open('x', newline='') as f:
    writer = csv.DictWriter(f, fieldnames=list(rows[0]))
    writer.writeheader()
    writer.writerows(rows)
print(OUTPUT, len(rows))
