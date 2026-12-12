#!/usr/bin/env python3
"""CRC only: stage a checkpoint-only continuation, without compiling or solving."""
from pathlib import Path
import hashlib
import shutil
import subprocess

base = Path('/groups/kareem/[用户]/L22_6/L22_6_T11_private/layered')
src = base/'lb0_active_n256_20261201_01'
dst = base/'lb0_active_n256_steady_20261201_01'
case = Path('cases/n256')

def sha(p):
    digest = hashlib.sha256()
    with p.open('rb') as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b''):
            digest.update(chunk)
    return digest.hexdigest()

def one(s, old, new):
    assert s.count(old) == 1, old
    return s.replace(old, new)

subprocess.run(['sha256sum','-c','SHA256SUMS'],cwd=src,check=True)
assert (src/'run.exitcode').read_text().strip() == '0'
for p,h in {
    'lb0_metrics.json':'94d7089edf5928e77d35a5a1decd41dc842719b6d6b21b34f993208a5ebcf096',
    str(case/'18000/k'):'3ab21eaa2b84e1b67ca3b68e752c0d462a092ff4b9ada241efcbae47f969a667',
    str(case/'18000/omega'):'c5c607e39c477de16b47f60f50dcfb527baccd39ffbc3b0a4ef5edb9a4d29207',
    'run_lb0.sh':'6fff78a255ca6a5bc5077ba1719bdecf487922c420982a2121aa2f50c06882de',
}.items():
    assert sha(src/p) == h, p
files = [Path(l.split(maxsplit=1)[1]) for l in (src/'SHA256SUMS').read_text().splitlines()]
files += [Path('run_lb0.sh')] if Path('run_lb0.sh') not in files else []
for d in ('0','18000','constant','system'):
    files += [p.relative_to(src) for p in (src/case/d).rglob('*') if p.is_file()]
files += [case/name for name in ('truth_C.npy','truth_k.npy','truth_omega.npy','case_meta.json')]
files = sorted(set(files))
dst.mkdir(mode=0o700)
for f in files:
    assert (src/f).is_file() and not (src/f).is_symlink(), f
    (dst/f).parent.mkdir(parents=True,exist_ok=True)
    shutil.copy2(src/f,dst/f)
    assert sha(src/f) == sha(dst/f), f
(dst/'SOURCE_SHA256SUMS').write_text(''.join(f'{sha(src/f)}  {f}\n' for f in files))
f=dst/case/'system/controlDict'
s=f.read_text(); s=one(s,'startTime 0','startTime 18000'); s=one(s,'endTime 18000','endTime 72000'); s=one(s,'writeInterval 6000','writeInterval 12000'); f.write_text(s)
f=dst/'score_lb0.py'; s=f.read_text(); s=one(s,'else 18000','else 72000'); s=one(s,'else 12000','else 60000'); s=one(s,'list(range(1,end+1))','list(range(18001,end+1))'); f.write_text(s)
f=dst/'run_lb0.sh'; s=f.read_text().replace(str(src),str(dst)); s=one(s,'L22_T11_Lb0_n256','L22_T11_Lb0_n256_steady'); s=one(s,'h_rt=00:30:00','h_rt=02:00:00'); s=s[:s.index('solve_case()')]+'''(cd cases/n256 && "$FOAM_USER_APPBIN/t11Lb0Foam" > solve.log 2>&1)
grep -q '^End$' cases/n256/solve.log
python3 score_lb0.py cases > lb0_metrics_steady_five_grids.json
'''; f.write_text(s)
(dst/'SHA256SUMS').write_text(''.join(f'{sha(dst/f)}  {f}\n' for f in files+[Path('SOURCE_SHA256SUMS')]))
subprocess.run(['bash','-n','run_lb0.sh'],cwd=dst,check=True)
subprocess.run(['sha256sum','--status','-c','SHA256SUMS'],cwd=dst,check=True)
for f in files:
    if f.suffix == '.py': compile((dst/f).read_bytes(),str(f),'exec')
print('staged',len(files),'input files',dst,'manifest',sha(dst/'SHA256SUMS'))
