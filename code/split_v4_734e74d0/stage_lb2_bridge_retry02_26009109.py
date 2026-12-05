"""Stage only first bridge: reuse identical L-b2 algebra with the fvModel RHS adapter."""
from pathlib import Path
import hashlib, shutil
P=Path('/groups/kareem/[用户]/L22_6/L22_6_T11_private')
A=P/'layered/lb2_20261130_01'
B=P/'cal_split_v4_734e74d0/formal_ref_kw_20261201_01'
R=P/'layered/lb2_bridge_entry_20261201_02'
def swap(s,x,y):
    assert s.count(x)==1,x
    return s.replace(x,y)
body=(A/'solver/t11Lb2Foam.C').read_bytes()
assert hashlib.sha256(body).hexdigest()=='75d4e30fd38686271dc9c98ee3c3588ee81a00b2e88ebdf2ca8e0a563db8f82f'
s=body.decode().replace('#include "bound.H"','#include "bound.H"\n#include "fvModels.H"')
s=swap(s,'    while (runTime.loop())','''    Foam::fvModels& models=Foam::fvModels::New(mesh);
    auto eqCheck = [&](const fvScalarMatrix& direct, const fvScalarMatrix& injected, const word& f)
    {
        const scalar d = gMax(mag(direct.source()-injected.source()));
        const scalar scale = gMax(mag(direct.source()));
        Info<< "BRIDGE_RHS " << f << ' ' << d << ' ' << scale << nl;
        if (!std::isfinite(d) || d>1e-12*Foam::max(scale,scalar(1e-30)))
            FatalErrorInFunction << "Source assembly mismatch" << exit(FatalError);
    };
    while (runTime.loop())''')
s=swap(s,'    Foam::fvModels& models','    const Foam::fvModels& models')
for field,var,lhs,rhs,src in [
 ('k','ke','fvm::div(phi,k)-fvm::laplacian(dk1(),k)+fvm::Sp(sk(),k)','pk()','Sk()'),
 ('omega','oe','fvm::div(phi,omega)-fvm::laplacian(do1(),omega)+fvm::Sp(so1(),omega)','po1()+cdLive','So()')]:
    original = ('        fvScalarMatrix ke('+lhs+'==pk()+Sk());') if field=='k' else ('        fvScalarMatrix oe('+lhs+'==po1()+So()+cdLive);')
    s=swap(s, original, f'''        fvScalarMatrix {var}({lhs}==models.source({field})+({rhs}));
        if (runTime.timeIndex()==1)
        {{
            fvScalarMatrix direct({original.split('Matrix '+var+'(',1)[1]}
            eqCheck(direct,{var},{field}.name());
        }}''')
s=swap(s,'        bound(f,dimensionedScalar', '''        forAll(before,i) if (!std::isfinite(before[i]))
            FatalErrorInFunction << "Nonfinite pre-bound: " << f.name() << exit(FatalError);
        bound(f,dimensionedScalar''')
R.mkdir(mode=0o700)
d=R/'case'; d.mkdir()
for folder in ('0','constant','system'):
    shutil.copytree(A/'cases/n16'/folder,d/folder,ignore=shutil.ignore_patterns('polyMesh'))
for n in ('truth_C.npy','truth_k.npy','truth_omega.npy'):
    shutil.copy2(A/'cases/n16'/n,d/n)
for n in ('grade_T11_v2.py','score_fields.py','check_lb_gate.py','generate_mms.py'):
    if n=='generate_mms.py':
        assert hashlib.sha256((A/n).read_bytes()).hexdigest()=='36f14db61c45be640a1df3fefb428b0f93104e1911b47fc8d33694bb5cba1f86'
    shutil.copy2(A/n,R/n)
for sub,src in [('solver',A/'solver'),('fvmodel',B/'fvmodel')]:
    (R/sub/'Make').mkdir(parents=True)
    for n in ('files','options'):
        shutil.copy2(src/'Make'/n,R/sub/'Make'/n)
(R/'solver/t11Lb2Foam.C').write_text(s)
shutil.copy2(B/'fvmodel/t11MmsSource.C',R/'fvmodel/t11MmsSource.C')
shutil.copy2(B/'cases/n16/constant/fvModels',d/'constant/fvModels')
PY='''import numpy as np
from pathlib import Path
from grade_T11_v2 import read_vector
from score_fields import read_scalar
p=Path('case'); n=1024
xyz=read_vector(p/'0/C',n)
sk=read_scalar(p/'constant/Sk',n); so=read_scalar(p/'constant/So',n)
with (p/'constant/mms_ref.tsv').open('x') as f:
    f.write(f'{n}\\n'); np.savetxt(f,np.column_stack((xyz,np.zeros((n,2)),sk,so)),fmt='%.17g')
'''
(R/'make_table.py').write_text(PY)
PY='''import json,re
from pathlib import Path
import numpy as np
from grade_T11_v2 import read_vector
from score_fields import read_scalar
p=Path('case'); n=1024
xyz=read_vector(p/'0/C',n); ie=np.rint(xyz[:,0]*16-.5).astype(int)+64*np.rint(xyz[:,2]*16-.5).astype(int)
assert len(set(ie))==n and np.allclose(xyz,np.load(p/'truth_C.npy')[ie],atol=1e-9,rtol=0)
log=(p/'solve.log').read_text(); out={}
for f in ('k','omega'):
    truth=np.load(p/f'truth_{f}.npy')[ie]; a=read_scalar(p/'12000'/f,n); b=read_scalar(p/'18000'/f,n)
    ref=read_scalar(Path('/groups/kareem/[用户]/L22_6/L22_6_T11_private/layered/lb2_20261130_01/cases/n16/18000')/f,n)
    err=np.linalg.norm(b-truth); assert np.isfinite(a).all() and np.isfinite(b).all() and err>0
    m=re.findall(rf'^LB2_BOUND (\\d+) {f} (\\d+) 1024$',log,re.M)
    assert [int(t) for t,_ in m]==list(range(1,18001))
    match=re.findall(rf'^BRIDGE_RHS {f} (\\S+) (\\S+)$',log,re.M); assert len(match)==1
    out[f]={'relative_error':float(err/np.linalg.norm(truth)),'drift_over_error':float(np.linalg.norm(b-a)/err),'bound_12000':int(m[11999][1]),'bound_18000':int(m[-1][1]),'cells':n,'direct_field_relative_difference':float(np.linalg.norm(b-ref)/np.linalg.norm(ref)),'matrix_source_max_difference':float(match[0][0]),'matrix_source_max_abs':float(match[0][1])}
print(json.dumps(out,indent=2,allow_nan=False))
'''
(R/'score_bridge.py').write_text(PY)
script='''#!/bin/bash
#$ -N T11_26009109_entry02
#$ -q long
#$ -l h_rt=01:00:00,m_mem_free=4G
#$ -hard -l hostname=!d24cepyc154*&!d24cepyc159*&!d24cepyc160*&!d24cepyc161*&!d24cepyc162*
#$ -r n
#$ -j y
#$ -o ROOT/scheduler.log
root=ROOT
umask 077
cd "$root" || exit 91
trap 's=$?; printf "%s\\n" "$s" > "$root/run.exitcode"' EXIT
module load openfoam/10.0/gcc/11.5.0 || exit 92
module load python/3.12.15 || exit 92
set -eo pipefail
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
export PYTHONPATH=/groups/kareem/[用户]/L22_6/L22_6_T11_private/preflight_v1/deps_v1
export FOAM_USER_APPBIN="$root/bin" FOAM_USER_LIBBIN="$root/lib"
mkdir bin lib
export LD_LIBRARY_PATH="$root/lib:$LD_LIBRARY_PATH"
sha256sum -c SHA256SUMS
python3 -c 'from grade_T11_v2 import read_vector; from score_fields import read_scalar'
(cd fvmodel && wmake libso) > compile_fvmodel.log 2>&1
(cd solver && wmake) > compile_solver.log 2>&1
(cd case && blockMesh && checkMesh && postProcess -func writeCellCentres -time 0) > mesh.log 2>&1
grep -q 'Mesh OK' mesh.log
python3 make_table.py
(cd case && "$FOAM_USER_APPBIN/t11Lb2Foam") > case/solve.log 2>&1
grep -q '^End$' case/solve.log
python3 score_bridge.py > bridge_metrics.json
'''
(R/'run.sh').write_text(script.replace('ROOT',str(R)))
(R/'EXPERIMENT_CARD.md').write_text('# T11 26009109 首级桥接：只换 MMS 源项入口\n\n① 假设：L-b2 的已装配方程不变时，将显式制造源通过 fvModel 注入，不改变其源向量与稳态场。\n\n② 唯一实验改动：`Sk/So` 由 v4 的 fvModel 表驱动入口注入。表由原 L-b2 的 `Sk/So` 和相同网格中心生成，不采用 v4 制造场。本例保持 L-b2 的网格、初边值、冻结 U/phi、F1/CD、生产、耗散、求解顺序及松弛；另外记录首步已装配源差和在限幅前遇首个非有限值即停止。生产封顶不在本作业内。\n\n③ 原 L-b2 求解器 SHA-256 `75d4e30fd38686271dc9c98ee3c3588ee81a00b2e88ebdf2ca8e0a563db8f82f`。实际部署清单见新根 `SHA256SUMS`，原数据只读。计算 CO-b3ddce7b；独立写盘许可 #0c6f0b35，预留 100,000,000 B，不挪用 #50420750。\n\n④ 新根 `/groups/kareem/[用户]/L22_6/L22_6_T11_private/layered/lb2_bridge_entry_20261201_02`；日志 `scheduler.log` 和 `case/solve.log`；作业号见独立登记记录。\n\n⑤ 2026-12-01 13:46（美东）写定：首步每场已装配源向量 max 差 ≤1e-12 × max(|直接装配源|, 1e-30)；12000→18000 步每场漂移 / 终态解误差 <1%，两检查点有限截断均为 0，无非有限值；终场两路径相对差 ≤1e−9 才视为本桥接入口等价。通过后方可单独测生产封顶并配对重算制造源。\n\n补记：2026-12-01 13:50:30 EST，第 2 项沿用 CO-b3ddce7b（复用确认 CO-1ebaddda）、写盘 #0c6f0b35（放行确认 #20fba3b7）；仅补 generate_mms.py，判据不变。\n')
with (R/'SHA256SUMS').open('x') as f:
    for p in sorted(R.rglob('*')):
        if p.is_file() and p.name!='SHA256SUMS': f.write(f'{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.relative_to(R)}\n')
print(R, hashlib.sha256((R/'SHA256SUMS').read_bytes()).hexdigest())
