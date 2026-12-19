import os, shutil, subprocess, sys
from pathlib import Path
root=Path(os.environ['PILOT_ROOT']); src=Path(sys.argv[1]); rc=int(sys.argv[2])
for name in ('run.stdout','run.stderr','run.exitcode'):
    payload=f'{rc}\n'.encode() if name=='run.exitcode' else None
    size=len(payload) if payload is not None else (src/name).stat().st_size
    b=int(subprocess.check_output(['du','-sb',str(root)]).split()[0]); n=sum(1 for _ in root.rglob('*')); s=os.statvfs(root)
    if n+1>32 or b+size+4096>10_000_000 or s.f_bavail*s.f_frsize-size-4096<450_000_000_000:
        sys.exit(14)
    with (root/name).open('xb') as f:
        if payload is not None: f.write(payload)
        else:
            with (src/name).open('rb') as fi: shutil.copyfileobj(fi,f)
sys.exit(rc)
