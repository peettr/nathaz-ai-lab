import shutil,subprocess,sys
from pathlib import Path
root,work=map(Path,sys.argv[1:3]); rc=sys.argv[3]
items={p.name:p for p in work.glob('*.log')}
for phase in ('first','second'):
    for p in (work/phase).glob('*'):
        if p.is_file() and p.suffix in ('.log','.json'):
            items[f'{phase}.{p.name}']=p
for name in ('smoke.json','smoke_checkpoint.tar'):
    if (work/name).is_file(): items[name]=work/name
for name,src in items.items():
    if name.endswith('.log'):
        with src.open('rb') as f:
            f.seek(-min(f.seek(0,2),500_000),2); data=f.read()
    else:
        assert src.stat().st_size<=20_000_000
        data=src.read_bytes()
    used=int(subprocess.check_output(['du','-sb',str(root)]).split()[0]); assert used+len(data)<49_000_000
    assert shutil.disk_usage('/groups/kareem').free>450_000_000_000+len(data)+65536
    with (root/name).open('xb') as f: f.write(data)
assert shutil.disk_usage('/groups/kareem').free>450_000_065_536
with (root/'run.exitcode').open('x') as f: f.write(rc+'\n')
