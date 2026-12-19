#!/usr/bin/env python3
"""Verify and extract only the static mesh/initial data and the t=80 restart."""
import hashlib
import json
import subprocess
import sys
from pathlib import Path


def restore(plan, dest):
    parent = Path(plan['precursor'])
    files = [(parent / name, expected) for name, expected in plan['archives'].items()]
    for src, expected in files:
        h = hashlib.sha256()
        with src.open('rb') as f:
            for chunk in iter(lambda: f.read(4 * 1024 * 1024), b''):
                h.update(chunk)
        if h.hexdigest() != expected:
            raise ValueError('archive digest mismatch: ' + str(src))
    for stage, components in ((40, ('constant', '0')), (80, ('80',))):
        arc = parent / f'checkpoint{stage}.tar'
        paths = [f'processor{i}/{c}' for i in range(48) for c in components]
        subprocess.run(['tar', '--no-same-owner', '--no-same-permissions', '-xf', str(arc), '-C', str(dest), '--', *paths], check=True)
    for i in range(48):
        base = dest / f'processor{i}'
        for folder, fields in [('constant/polyMesh', ('points', 'faces', 'owner', 'neighbour', 'boundary', 'cellProcAddressing', 'faceProcAddressing', 'pointProcAddressing')), ('0', ('U', 'p', 'nut', 'nuTilda')), ('80', ('U', 'p', 'nut', 'nuTilda', 'phi', 'uniform/time'))]:
            for field in fields:
                file = base / folder / field
                if not any(p.is_file() and p.stat().st_size for p in (file, file.with_name(file.name+'.gz'))):
                    raise ValueError(f'missing restart input {file}')


if __name__ == '__main__':
    restore(json.loads(Path(sys.argv[1]).read_text()), Path(sys.argv[2]))
