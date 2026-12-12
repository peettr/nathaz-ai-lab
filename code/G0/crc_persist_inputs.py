"""CRC I/O adapter; does not change the G0 science pipeline."""
import os
from pathlib import Path
import shutil
import subprocess
import crc_cpu_driver as driver

ROOT = Path(os.environ['ROOT_G0'])
SCRATCH = Path(os.environ['G0_SCRATCH'])
assert ROOT == Path('/groups/kareem/[用户]/L26.28_v2_G0_20261207')
assert Path.cwd() == SCRATCH == driver.ROOT
p = driver.pipeline
model, stage = p.model, p.stage


def permit(n):
    free = int(subprocess.check_output(['df', '-B1', '--output=avail', str(ROOT)], text=True).split()[-1])
    usage = int(subprocess.check_output(['du', '-sb', str(ROOT)], text=True).split()[0])
    if free < 450_000_000_000 or usage + n + 1_000_000 > 5_000_000_000:
        raise RuntimeError(f'group disk gate: free={free}, root_bytes={usage}, next_bytes={n}')


def retain(src, digest):
    dst = ROOT / src.name
    permit(src.stat().st_size)
    with src.open('rb') as data, dst.open('xb') as out:
        while block := data.read(8 << 20):
            # Each new block is bounded by the full-file reservation and free-space gate.
            permit(len(block))
            out.write(block)
    if p.sha(dst) != digest:
        raise RuntimeError(f'retained data hash mismatch: {dst}')


def checked_model(h):
    src, rec = model(h)
    retain(src, rec['sha256'])
    return src, rec


def checked_stage(case):
    rec = stage(case)
    import json
    expected = json.loads((SCRATCH / 'r12_provenance.json').read_text())['era5'][case]
    if any(rec[k] != expected[k] for k in ('sha256', 'source', 'time')):
        raise RuntimeError(f'{case}: re-extracted initial state differs from r12')
    retain(SCRATCH / f'{case}_initial.npz', rec['sha256'])
    return rec


p.model = checked_model
p.stage = checked_stage
driver.main()
