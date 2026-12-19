#!/usr/bin/env python3
"""CRC-only L-b0 fixture builder; requires private analytic modules beside it."""
import argparse
import re
from pathlib import Path

import numpy as np
from build_cases import foam, make_case, write
from generate_lb0_mms import evaluate_lb0

FIELDS = {'Dk': '0 2 -1 0 0 0 0', 'Do': '0 2 -1 0 0 0 0',
          'sink_k': '0 0 -1 0 0 0 0', 'sink_o': '0 0 -1 0 0 0 0',
          'Pk': '0 2 -3 0 0 0 0', 'Po': '0 0 -2 0 0 0 0',
          'Sk': '0 2 -3 0 0 0 0', 'So': '0 0 -2 0 0 0 0'}


def replace_one(path, pattern, new):
    txt, count = re.subn(pattern, lambda _: new, path.read_text())
    if count != 1:
        raise ValueError(f'expected unique anchor: {path} {pattern}')
    path.write_text(txt)


def build(root, n, steps, write_every):
    make_case(root, n, steps)
    nx = 4*n
    x, z = (np.arange(nx)+.5)/n, (np.arange(n)+.5)/n
    X, Z = np.meshgrid(x,z)
    centers = evaluate_lb0(X.ravel(),Z.ravel())
    points = {'left': (np.zeros(n),z), 'right': (np.full(n,4.),z),
              'bottom': (x,np.zeros(nx)), 'top': (x,np.ones(nx))}
    edge = {patch:evaluate_lb0(*xy) for patch,xy in points.items()}
    def arr(v, nrow):
        a = np.broadcast_to(v, (nrow,))
        if not np.all(np.isfinite(a)):
            raise ValueError('non-finite analytic input')
        return a
    for f in ('k','omega'):
        val = arr(centers[f], nx*n)
        if np.min(val) <= 0:
            raise ValueError(f'nonpositive analytic {f}')
        np.save(root/f'truth_{f}.npy', val, allow_pickle=False)
        replace_one(root/'0'/f,r'internalField uniform [^;]+;',f'internalField {foam(val)};')
    for f, dims in FIELDS.items():
        body = f'dimensions [{dims}];\ninternalField {foam(arr(centers[f],nx*n))};\nboundaryField {{\n'
        for p,(xx,_) in points.items():
            body += f'{p} {{ type fixedValue; value {foam(arr(edge[p][f],len(xx)))}; }}\n'
        write(root,'constant/'+f,'volScalarField',body+'sides {type empty;}\n}')
    replace_one(root/'system'/'controlDict',r'application simpleFoam;', 'application t11Lb0Foam;')
    replace_one(root/'system'/'controlDict',r'writeInterval \d+;',f'writeInterval {write_every};')


if __name__ == '__main__':
    p=argparse.ArgumentParser()
    p.add_argument('output',type=Path)
    p.add_argument('--smoke',action='store_true')
    a=p.parse_args()
    a.output.mkdir()
    for n in ((16,) if a.smoke else (16,32,64,128)):
        build(a.output/f'n{n}',n,30 if a.smoke else 6000,15 if a.smoke else 3000)
