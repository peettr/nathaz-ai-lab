from pathlib import Path
import sys,hashlib
s=sys.stdin.read(); compile(s,'score_split_grid.py','exec')
ds=sorted(Path().glob('formal_*_20261201_01'))
assert len(ds)==8 and all(not (d/'run.exitcode').exists() and not (d/'scheduler.log').exists() for d in ds)
for d in ds:
    p=d/'score_split_grid.py'; p.write_text(s)
    q=d/'SHA256SUMS'; rows=[x for x in q.read_text().splitlines() if not x.endswith(p.name)]; rows.append(hashlib.sha256(p.read_bytes()).hexdigest()+'  '+p.name); q.write_text('\n'.join(rows)+'\n')
