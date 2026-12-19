from pathlib import Path
import hashlib, shutil, re, os
p=Path('/groups/kareem/[用户]/L22_6/L22_6_T11_private/layered')
s=p/'lb0_20261130_01'
r=p/'lb0_steady_20261130_01'
assert (s/'run.exitcode').read_text().strip()=='0'
c=s/'cases/n128'
expected={'bin/t11Lb0Foam':'632c990c1fb75dbda4d33239a1f9f91ea351c057297e44761aff45e012dbc545','cases/n128/system/controlDict':'e75601d463cddaa22f45d331a024a4fd247130580e3f36ceecba57e83fea6b3f','cases/n128/6000/k':'101fd6ad6c3369263f90656dcf5079e7458121f6c3bc74bda7a358d1a71ffcd8','cases/n128/6000/omega':'d9322a1b2081d842160e0c245beb50b9c07302978cb06bb48895838d57558d01'}
def sha(f): return hashlib.sha256(f.read_bytes()).hexdigest()
assert all(sha(s/k)==v for k,v in expected.items())
assert all((c/k).is_dir() for k in ('0','6000','constant','system'))
os.umask(0o077)
r.mkdir(exist_ok=False)
d=r/'cases/n128'; d.mkdir(parents=True)
for name in ('0','6000','constant','system'):
    shutil.copytree(c/name,d/name)
for f in c.glob('truth_*.npy'): shutil.copy2(f,d/f.name)
for name in ('grade_T11_v2.py','score_fields.py','check_lb_gate.py','lb0_metrics.json'):
    shutil.copy2(s/name,r/name)
shutil.copytree(s/'bin',r/'bin')
assert all(sha(r/k)==v for k,v in expected.items())
f=d/'system/controlDict'; t=f.read_text()
for a,b in [('startTime 0','startTime 6000'),('endTime 6000','endTime 18000'),('writeInterval 3000','writeInterval 6000')]:
    assert t.count(a)==1; t=t.replace(a,b)
f.write_text(t)
(r/'score_steady.py').write_text('''import json,re
from pathlib import Path
import numpy as np
from grade_T11_v2 import read_vector
from score_fields import read_scalar
from check_lb_gate import evaluate
d=Path('cases/n128'); n=128; count=4*n*n
actual=read_vector(d/'0/C',count); exact_c=np.load(d/'truth_C.npy',allow_pickle=False)
ix=np.rint(actual[:,0]*n-.5).astype(int); iz=np.rint(actual[:,2]*n-.5).astype(int); ii=ix+4*n*iz
assert np.all((0<=ix)&(ix<4*n)&(0<=iz)&(iz<n)) and len(set(ii))==count and np.allclose(actual,exact_c[ii],atol=1e-9,rtol=0)
log=(d/'solve.log').read_text(); row={'nz':n}
for f in ('k','omega'):
    exact=np.load(d/f'truth_{f}.npy',allow_pickle=False)[ii]
    a=read_scalar(d/'18000'/f,count); b=read_scalar(d/'12000'/f,count)
    assert np.isfinite(a).all() and np.isfinite(b).all()
    v=[tuple(map(int,m)) for m in re.findall(rf'^LB0_BOUND (\\d+) {f} (\\d+) (\\d+)$',log,re.M)]
    indices=[t for t,_,_ in v]
    assert indices in (list(range(6001,18001)),list(range(1,12001))) and all(c==count for _,_,c in v)
    scale=np.linalg.norm(exact)
    row[f]=dict(error=float(np.linalg.norm(a-exact)/scale),late_drift=float(np.linalg.norm(a-b)/scale),final_modified=v[-1][1],time_steps_modified=sum(k>0 for _,k,_ in v),cells=count)
rows=json.loads(Path('lb0_metrics.json').read_text())['grids'][:3]+[row]
print(json.dumps(dict(grids=rows,gate=evaluate(rows),checkpoints=[12000,18000]),allow_nan=False,indent=2))
''')
(r/'run_steady.sh').write_text(f'''#!/bin/bash
#$ -N L22_T11_Lb0_steady
#$ -q long
#$ -l h_rt=04:00:00,m_mem_free=4G
#$ -hard -l hostname=!(d24cepyc154*|d24cepyc159*|d24cepyc160*|d24cepyc161*|d24cepyc162*)
#$ -j y
#$ -o {r}/scheduler.log
umask 077
root={r}
cd "$root" || exit 91
trap 'rc=$?; printf "%s\\n" "$rc" > "$root/run.exitcode"' EXIT
module load openfoam/10.0/gcc/11.5.0 || exit 92
module load python/3.12.15 || exit 92
set -eo pipefail
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
export PYTHONPATH=/groups/kareem/[用户]/L22_6/L22_6_T11_private/preflight_v1/deps_v1
sha256sum -c SHA256SUMS || exit 3
test ! -e cases/n128/12000 && test ! -e cases/n128/18000 || exit 4
(cd cases/n128 && "$root/bin/t11Lb0Foam" > solve.log 2>&1 && grep -q '^End$' solve.log)
python3 score_steady.py > lb0_steady_metrics.json
''')
files=sorted(f for f in r.rglob('*') if f.is_file()); (r/'SHA256SUMS').write_text(''.join(f'{sha(f)}  {f.relative_to(r)}\n' for f in files))
print(r, len(files), sha(r/'SHA256SUMS'))
