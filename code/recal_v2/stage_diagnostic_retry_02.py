from pathlib import Path
import hashlib
import re
import shutil

base = Path('/groups/kareem/[用户]/L22_6/L22_6_T11_private/v2')
old = base/'diagnostic_20261130_01'
new = base/'diagnostic_20261130_02'
manifest = (old/'configuration.sha256').read_text().splitlines()
entries = [line.split(maxsplit=1) for line in manifest]
sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
for digest, name in entries:
    if sha(old/name) != digest:
        raise RuntimeError(f'baseline mismatch: {name}')
name = 'direct/t11DirectFoam.C'
p = (old/name).read_text().splitlines(keepends=True)
for i, marker in [(84, 'T11_RES continuity'), (85, 'T11_RES U')]:
    if marker not in p[i] or p[i].count('<< sqrt(') != 1:
        raise RuntimeError(f'unexpected C++ anchor at {i+1}')
    p[i] = p[i].replace('<< sqrt(', '<< Foam::sqrt(')
script = (old/'run_diagnostic_RES.sh').read_text()
assert script.count(str(old)) == 2
script = script.replace(str(old), str(new))
new.mkdir(mode=0o700, exist_ok=False)
skip = {'compile.log','run.exitcode','scheduler.log','bin','cases','configuration.sha256','recovery_card_02.md'}
shutil.copytree(old, new, dirs_exist_ok=True, ignore=lambda d, names: [n for n in names if (Path(d)==old and n in skip) or n.startswith('linux') or n.endswith('.dep')])
(new/name).write_text(''.join(p))
(new/'run_diagnostic_RES.sh').write_text(script)
(new/'configuration.sha256').write_text(''.join(f'{sha(new/n)}  {n}\n' for _, n in entries))
changed = [str(f.relative_to(new)) for f in new.rglob('*') if f.is_file() and (old/f.relative_to(new)).is_file() and sha(f)!=sha(old/f.relative_to(new))]
assert set(changed)=={'run_diagnostic_RES.sh','configuration.sha256',name}, changed
print('Staged',new,'compile source SHA256',sha(new/name))
