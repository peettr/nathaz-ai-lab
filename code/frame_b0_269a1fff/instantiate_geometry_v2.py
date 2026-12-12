#!/usr/bin/env python3
"""B0 frame geometry adapter: only one-bay setback rows change (#e1234671)."""
import sys
from pathlib import Path

if not Path(__file__).with_name('instantiate_geometry.py').is_file():
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from instantiate_geometry import frame as frame_v1


def frame(row):
    g = frame_v1(row)
    if int(row['bay_count']) != 1 or row['irregularity'] != 'setback':
        return g
    n = int(row['floor_count'])
    k = max(2, n // 2)
    width = g['bay_width_m']
    half = round(width / 2, 8)
    split = f'n{k:02d}_transfer'
    for node in g['nodes']:
        if node['floor'] > k and node['id'].endswith('_01'):
            node['x_m'] = half
    y = next(node['y_m'] for node in g['nodes'] if node['id'] == f'n{k:02d}_00')
    g['nodes'].append({'id': split, 'x_m': half, 'y_m': y, 'fixed': False, 'floor': k})
    beam = next(elem for elem in g['elements'] if elem['id'] == f'b{k:02d}_00')
    beam['j'] = split
    beam['transfer_beam'] = True
    g['elements'].append({**beam, 'id': f'b{k:02d}_transfer', 'i': split,
                          'j': f'n{k:02d}_01'})
    column = next(elem for elem in g['elements'] if elem['id'] == f'c{k+1:02d}_01')
    column['i'] = split
    g['floor_width_m'] = {i: width if i <= k else width / 2 for i in range(1, n + 1)}
    g['floor_mass_weights'] = {
        i: ({f'n{i:02d}_00': .25, split: .5, f'n{i:02d}_01': .25} if i == k else
            {f'n{i:02d}_00': .5, f'n{i:02d}_01': .5}) for i in range(1, n + 1)
    }
    g['transfer_level'] = k
    g['transfer_section_rule'] = 'same as beam section of transfer floor'
    return g
