"""Stage only manifest-listed inputs into a fresh CRC smoke retry directory."""
from pathlib import Path
import hashlib
import shutil

parent = Path('/groups/kareem/[用户]/L22_6/L22_6_T11_private/cal_split_b999d4d5')
src = parent / 'smoke_20261201_01'
dst = parent / 'smoke_20261201_02'

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

items = []
for line in (src / 'SHA256SUMS').read_text().splitlines():
    expected, name = line.split(maxsplit=1)
    p = Path(name)
    if p.is_absolute() or '..' in p.parts or digest(src / p) != expected:
        raise ValueError(name)
    items.append(p)
assert len(items) == len(set(items)) == 25
edits = {
    Path('direct/createFields.H'): ('if (t11Frozen)\n', 'if (runTime.controlDict().lookupOrDefault<bool>("t11Frozen",false))\n', 1),
    Path('run_smoke.sh'): (str(src), str(dst), 2),
}
updated = {}
for p, (old, new, count) in edits.items():
    text = (src / p).read_text()
    if text.count(old) != count:
        raise ValueError(f'{p}: expected {count} anchors')
    updated[p] = text.replace(old, new)
dst.mkdir(mode=0o700, exist_ok=False)
for p in items:
    target = dst / p
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src / p, target)
    if p in updated:
        target.write_text(updated[p])
(dst / 'SHA256SUMS').write_text(''.join(f'{digest(dst / p)}  ./{p.as_posix()}\n' for p in items))
print(f'Staged {len(items)} inputs; only changes: {list(map(str, updated))}')
