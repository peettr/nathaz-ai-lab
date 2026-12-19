#!/usr/bin/env python3
"""On CRC: verify/copy L-a inputs into a fresh retry root. Never compile or submit."""
import argparse
import hashlib
import re
from pathlib import Path
import shutil

p = argparse.ArgumentParser()
p.add_argument('--stage', action='store_true', help='write the new CRC root after resource approval')
p.add_argument('--card', type=Path, help='local CRC copy of current experiment card for staging')
a = p.parse_args()
base = Path('/groups/kareem/[用户]/L22_6/L22_6_T11_private')
old = base / 'layered/la_20261130_01'
new = base / 'layered/la_20261130_02'
ref = base / 'v2/diagnostic_20261130_02/direct'
extra = {
    't11DirectSSTBase.C': '1e6424452c684d3ee7fc610015d09e792add253842d4e6f95f57a7984e51f033',
    't11DirectSST.C': '72902b08c9cb5a77b465632b9c535e315ff47700db01db6223be86fae1709414',
}

def sha(b):
    return hashlib.sha256(b).hexdigest()

if new.exists() or new.is_symlink():
    raise SystemExit(f'Refusing to overwrite {new}')
inputs = {}
for line in (old / 'configuration.sha256').read_text().splitlines():
    expected, name = line.split(maxsplit=1)
    rel = Path(name)
    if rel.is_absolute() or '..' in rel.parts or rel in inputs:
        raise SystemExit(f'Invalid manifest entry: {name}')
    data = (old / rel).read_bytes()
    if sha(data) != expected:
        raise SystemExit(f'Baseline hash mismatch: {name}')
    inputs[rel] = data
for name, expected in extra.items():
    rel = Path('direct') / name
    if rel in inputs or (old / rel).exists():
        raise SystemExit(f'Expected missing old dependency: {rel}')
    data = (ref / name).read_bytes()
    if sha(data) != expected:
        raise SystemExit(f'Dependency hash mismatch: {name}')
    inputs[rel] = data
for rel, data in inputs.items():
    if rel.parent != Path('direct'):
        continue
    for name in re.findall(rb'^\s*#\s*include\s*["<]([^">]+)[">]', data, re.M):
        dep = Path(name.decode())
        if (ref / dep).is_file() or dep.name.startswith('t11Direct'):
            if rel.parent / dep not in inputs:
                raise SystemExit(f'Missing local include: {rel} -> {dep}')
            print(f'LOCAL INCLUDE {rel} -> {dep}')
for filename in ('files', 'options'):
    if Path('direct/Make') / filename not in inputs:
        raise SystemExit(f'Missing Make/{filename}')
script = Path('run_la.sh')
if script not in inputs or inputs[script].count(str(old).encode()) != 2:
    raise SystemExit('Unexpected wrapper root anchors')
inputs[script] = inputs[script].replace(str(old).encode(), str(new).encode())
anchor = b'sha256sum -c configuration.sha256'
if inputs[script].count(anchor) != 1:
    raise SystemExit('Unexpected manifest check anchor')
inputs[script] = inputs[script].replace(anchor, b'sha256sum -c SHA256SUMS || exit 3')
for rel, data in sorted(inputs.items()):
    print(sha(data), rel)
if a.stage:
    if not a.card or not a.card.is_file():
        raise SystemExit('Pass the current experiment card with --card')
    new.mkdir(mode=0o700)
    for rel, data in inputs.items():
        target = new / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open('xb') as f:
            f.write(data)
    manifest = ''.join(f'{sha(data)}  {rel}\n' for rel, data in sorted(inputs.items()))
    (new / 'SHA256SUMS').write_text(manifest)
    shutil.copyfile(a.card, new / 'EXPERIMENT_CARD.md')
    print('STAGED', new)
else:
    print('READ-ONLY CHECK; no new root written')
