"""Conservative branch-entry gate; the wrapper still needs bounded log return."""
import os
from pathlib import Path
import subprocess


def check():
    root = Path(os.environ['PILOT_ROOT']).resolve(strict=True)
    expected = Path('/groups/kareem/[用户]/L26_33_20261207/f178_maxwell_e9af9f1a')
    if root != expected:
        raise RuntimeError('unexpected run root')
    fs = os.statvfs('/groups/kareem')
    size = int(subprocess.check_output(['du', '-sb', '--', str(root)]).split()[0])
    entries = sum(1 for _ in root.rglob('*'))
    if fs.f_bavail * fs.f_frsize < 450_000_000_000 or size > 9_000_000 or entries >= 190:
        raise RuntimeError(f'group write headroom gate: {size=} {entries=}')
