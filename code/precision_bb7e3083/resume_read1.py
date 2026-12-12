#!/usr/bin/env python3
"""From the immutable discard5 checkpoint, run the frozen read1 only."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess as sp
import sys
import tempfile


def main():
    root = Path.cwd()
    cfg = json.loads((root/'chain.json').read_text())
    if str(root) != cfg['root']:
        raise RuntimeError('incorrect run root')
    scratch = Path(os.environ['TMPDIR']).resolve(strict=True)
    if shutil.disk_usage(scratch).free < 30_000_000_000 or not os.access(scratch, os.W_OK):
        raise RuntimeError('insufficient local scratch')
    if not sp.check_output(['findmnt','-n','-o','SOURCE','-T',str(scratch)], text=True).startswith('/dev/'):
        raise RuntimeError('scratch not a local block device')
    names = [f'processor{i}' for i in range(48)]
    segment = root/cfg['run']/'read1_01'
    frozen = json.loads((segment/'segment.json').read_text())
    if frozen['phase'] != 'read1' or frozen['perturb'] or frozen['dr'] or frozen['start'] != frozen['stats_start']:
        raise RuntimeError('unexpected read1 input')
    def extract(path, digest, dest, members):
        with open(path, 'rb') as f:
            h = hashlib.sha256()
            for block in iter(lambda: f.read(4*1024*1024), b''):
                h.update(block)
        if h.hexdigest() != digest:
            raise RuntimeError(f'SHA256 mismatch: {path}')
        sp.run(['tar','--no-same-owner','--no-same-permissions','-xf',path,'-C',str(dest),'--',*members],check=True)
    with tempfile.TemporaryDirectory(prefix='w2-resume-',dir=scratch) as temp:
        base = Path(temp)
        mesh, fields = base/'mesh', base/'fields'
        mesh.mkdir(); fields.mkdir()
        extract(cfg['mesh'],cfg['mesh_sha'],mesh,[f'{r}/{p}' for r in names for p in ('constant','0')])
        extract(cfg['checkpoint'],cfg['checkpoint_sha'],fields,[f"{r}/{cfg['checkpoint_time']}" for r in names])
        sp.run([sys.executable,'-u',str(root/'run_replica_segment.py'),str(segment),str(mesh),str(fields),str(root/'read1.tar'),'--shared-filesystem','/groups/kareem','--group-floor','450000000000','--return-cap',sys.argv[1]],check=True)


if __name__ == '__main__':
    main()
