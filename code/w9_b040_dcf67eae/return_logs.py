import os,sys,shutil
from pathlib import Path
from write_gate import inventory,WriteStop
root=Path(os.environ['PILOT_ROOT']); scratch=Path(sys.argv[1]); rc=int(sys.argv[2])
# After a hard stop do not attempt any further group writes.
if rc==14: sys.exit(14)
try:
    from mirror import sync
    sync()
    for name in ('run.stderr',):
        src=scratch/name; inventory(src.stat().st_size)
        with src.open('rb') as fi,(root/name).open('xb') as fo: shutil.copyfileobj(fi,fo)
    payload=f'{rc}\n'.encode(); inventory(len(payload))
    with (root/'run.exitcode').open('xb') as f: f.write(payload)
except WriteStop:
    sys.exit(14)
sys.exit(rc)
