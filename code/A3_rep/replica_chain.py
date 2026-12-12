#!/usr/bin/env python3
"""Drive frozen discard5/read1 dictionaries; intermediate checkpoint stays in TMPDIR."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess as sp
import sys
import tarfile
import tempfile


def digest(path):
    with path.open('rb') as f:
        h = hashlib.sha256()
        for buf in iter(lambda: f.read(4 * 1024 * 1024), b''):
            h.update(buf)
        return h.hexdigest()


def extract_inputs(path, expected, target, members):
    if digest(path) != expected:
        raise RuntimeError(f'archive hash mismatch: {path}')
    sp.run(['tar', '--no-same-owner', '--no-same-permissions', '-xf', str(path), '-C', str(target), '--', *members], check=True)


def main():
    root = Path.cwd()
    p = json.loads((root/'chain.json').read_text())
    if p['root'] != str(root):
        raise RuntimeError('incorrect replica root')
    scratch = Path(os.environ['TMPDIR']).resolve(strict=True)
    if shutil.disk_usage(scratch).free < 30_000_000_000 or not os.access(scratch, os.W_OK):
        raise RuntimeError('insufficient local scratch')
    ranks = [f'processor{i}' for i in range(48)]
    first, second = [root/p['run']/phase for phase in ('discard5_01','read1_01')]
    a, b = [json.loads((x/'segment.json').read_text()) for x in (first, second)]
    if not (a['perturb'] and not b['perturb'] and not a['dr'] and not b['dr'] and a['end'] == b['start'] == b['stats_start']):
        raise RuntimeError('inconsistent segment chain')
    with tempfile.TemporaryDirectory(prefix='w2-rep-input.', dir=scratch) as td:
        td = Path(td)
        mesh, initial, intermediate = [td/k for k in ('mesh','initial','intermediate')]
        for target in (mesh, initial, intermediate):
            target.mkdir()
        extract_inputs(Path(p['mesh']), p['mesh_sha'], mesh, [f'{r}/{k}' for r in ranks for k in ('constant','0')])
        extract_inputs(Path(p['discard20']), p['discard20_sha'], initial, [f"{r}/{p['discard20_time']}" for r in ranks])
        def run(segment, input_dir, archive, cap):
            return json.loads(sp.check_output([sys.executable, '-u', str(root/'run_replica_segment.py'), str(segment), str(mesh), str(input_dir), str(archive), '--shared-filesystem','/groups/kareem','--group-floor','450000000000','--return-cap',str(cap)], text=True))
        local_tar = td/'discard5.tar'
        first_receipt = run(first, initial, local_tar, 1_000_000_000)
        time_name = first_receipt['time']
        with tarfile.open(local_tar) as tf:
            names = [f'{r}/{time_name}' for r in ranks]
            entries = [m for m in tf if any(m.name == n or m.name.startswith(n+'/') for n in names)]
            if not set(names) <= {m.name for m in entries}:
                raise RuntimeError('intermediate checkpoint missing ranks')
            tf.extractall(intermediate, entries)
            audit = json.load(tf.extractfile('perturb.log'))
        if audit['seed'] != p['seed'] or not (0 < audit['modified_cells'] <= audit['total_cells']):
            raise RuntimeError('perturbation audit mismatch')
        # Never open statistical values; publish only the allowlisted second-stage archive.
        second_receipt = run(second, intermediate, root/'read1.tar', int(sys.argv[1]))
        print(json.dumps({'discard5':first_receipt,'perturbation':audit,'read1':second_receipt}, sort_keys=True))

if __name__ == '__main__':
    main()
