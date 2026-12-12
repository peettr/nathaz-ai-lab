"""Stage the L-b0-only adapter in a new, private CRC run root."""
from pathlib import Path
import hashlib, shutil, subprocess, sys
parent = Path('/groups/kareem/[用户]/L22_6/L22_6_T11_private/layered')
r = parent/'lb0_20261130_01'
incoming = Path(sys.argv[1])
items = ('prepare_lb0_mms.py','build_lb0_cases.py','check_lb_gate.py','EXPERIMENT_CARD_lb0.md')
base = parent/'la_20261130_02'
expected = {'generate_mms.py':'36f14db61c45be640a1df3fefb428b0f93104e1911b47fc8d33694bb5cba1f86', 'build_cases.py':'d90f72d5f46100ec9e86e74f35fcd83bcc63fa466361455041f293fa27793288'}
for name,h in expected.items():
    assert hashlib.sha256((base/name).read_bytes()).hexdigest()==h, name
r.mkdir(mode=0o700)
for name in items: shutil.copyfile(incoming/name,r/name)
for name in (*expected,'score_fields.py','grade_T11_v2.py'): shutil.copyfile(base/name,r/name)
subprocess.run([sys.executable,str(r/'prepare_lb0_mms.py'),'--out',str(r/'generate_lb0_mms.py')],check=True)
b = r/'build_lb0_cases.py'
s = b.read_text()
old = '    centers = evaluate_lb0(X.ravel(),Z.ravel())'
assert s.count(old)==1
b.write_text(s.replace(old,old+'''\n    import sympy as sp
    from generate_lb0_mms import psi_expr
    px,pz=sp.symbols('x z')
    xv,zv=np.meshgrid(np.arange(nx+1)/n,np.arange(n+1)/n)
    vals=np.broadcast_to(sp.lambdify((px,pz),psi_expr(px,pz),'numpy')(xv,zv),xv.shape).ravel()
    assert np.all(np.isfinite(vals))
    (root/'constant'/'psiPoints').write_text(str(vals.size)+'\\n(\\n'+'\\n'.join(format(v,'.17g') for v in vals)+'\\n)\\n')'''))
(r/'solver/Make').mkdir(parents=True)
(r/'solver/Make/files').write_text('t11Lb0Foam.C\nEXE = $(FOAM_USER_APPBIN)/t11Lb0Foam\n')
(r/'solver/Make/options').write_text('EXE_INC = -I$(LIB_SRC)/finiteVolume/lnInclude -I$(LIB_SRC)/meshTools/lnInclude\nEXE_LIBS = -lfiniteVolume -lmeshTools\n')
(r/'solver/t11Lb0Foam.C').write_text(r'''#include "fvCFD.H"
#include "IFstream.H"
#include "bound.H"
#include <cmath>
using namespace Foam;
int main(int argc, char *argv[])
{
    #include "setRootCase.H"
    #include "createTime.H"
    #include "createMesh.H"
    const label n = std::lround(std::sqrt(double(mesh.nCells()/4)));
    const label nx=4*n;
    if (mesh.nCells()!=nx*n) FatalErrorInFunction << "Unexpected structured mesh size" << exit(FatalError);
    IFstream in(runTime.constant()/"psiPoints");
    scalarList psi(in);
    if (psi.size()!=(nx+1)*(n+1)) FatalErrorInFunction << "Wrong psi table size" << exit(FatalError);
    auto at = [&](label ix,label iz) -> scalar
    {
        if (ix<0 || ix>nx || iz<0 || iz>n) FatalErrorInFunction << "Bad vertex index" << exit(FatalError);
        return psi[ix+(nx+1)*iz];
    };
    surfaceScalarField phi(IOobject("phi",runTime.timeName(),mesh,IOobject::NO_READ,IOobject::NO_WRITE),mesh,dimensionedScalar("zero",dimVolume/dimTime,0));
    auto flux = [&](const vector& fc,const vector& sf) -> scalar
    {
        const scalar x=fc.x()*n,z=fc.z()*n;
        if (mag(sf.y())>mag(sf.x())+mag(sf.z())) return 0;
        if (mag(sf.x())>mag(sf.z()))
        {
            const label i=std::lround(x),j=std::lround(z-0.5);
            return (sf.x()>0 ? 0.01 : -0.01)*(at(i,j+1)-at(i,j));
        }
        const label i=std::lround(x-0.5),j=std::lround(z);
        return (sf.z()>0 ? -0.01 : 0.01)*(at(i+1,j)-at(i,j));
    };
    forAll(phi, i) phi[i]=flux(mesh.Cf()[i],mesh.Sf()[i]);
    forAll(phi.boundaryField(), p)
    {
        auto& pf=phi.boundaryFieldRef()[p];
        forAll(pf,i) pf[i]=flux(mesh.Cf().boundaryField()[p][i],mesh.Sf().boundaryField()[p][i]);
    }
    const scalar maxDiv=gMax(mag(fvc::div(phi)().primitiveField()));
    Info<< "LB0_MAX_DIV " << maxDiv << nl;
    if (maxDiv>1e-10) FatalErrorInFunction << "Nonconservative frozen flux" << exit(FatalError);
    auto coef = [&](const word& name)
    {
        return autoPtr<volScalarField>(new volScalarField(IOobject(name,runTime.constant(),mesh,IOobject::MUST_READ,IOobject::NO_WRITE),mesh));
    };
    const auto Dk=coef("Dk"), Do=coef("Do"), sk=coef("sink_k"), so=coef("sink_o"), pk=coef("Pk"), po=coef("Po"), Sk=coef("Sk"), So=coef("So");
    volScalarField k(IOobject("k",runTime.timeName(),mesh,IOobject::MUST_READ,IOobject::AUTO_WRITE),mesh);
    volScalarField omega(IOobject("omega",runTime.timeName(),mesh,IOobject::MUST_READ,IOobject::AUTO_WRITE),mesh);
    auto positivity = [&](volScalarField& f)
    {
        const scalarField before(f.primitiveField());
        bound(f,dimensionedScalar("floor",f.dimensions(),small));
        label modified=0;
        forAll(before,i) { if (before[i]!=f[i]) ++modified; }
        Info<< "LB0_BOUND " << runTime.timeIndex() << ' ' << f.name() << ' ' << modified << ' ' << before.size() << nl;
    };
    while (runTime.loop())
    {
        fvScalarMatrix ke(fvm::div(phi,k)-fvm::laplacian(Dk(),k)+fvm::Sp(sk(),k)==pk()+Sk());
        ke.relax(); ke.solve(); positivity(k);
        fvScalarMatrix oe(fvm::div(phi,omega)-fvm::laplacian(Do(),omega)+fvm::Sp(so(),omega)==po()+So());
        oe.relax(); oe.solve(); positivity(omega);
        runTime.write();
    }
    Info<< "End" << nl;
    return 0;
}
''')
(r/'score_lb0.py').write_text('''import json,re,sys
from pathlib import Path
import numpy as np
from grade_T11_v2 import read_vector
from score_fields import read_scalar
from check_lb_gate import evaluate
cases=Path(sys.argv[1]); smoke=sys.argv[2:] == ['smoke']; end=30 if smoke else 6000
rows=[]
for n in ((16,) if smoke else (16,32,64,128)):
    d=cases/f'n{n}'; count=4*n*n
    actual=read_vector(d/'0/C',count); exact_c=np.load(d/'truth_C.npy',allow_pickle=False)
    ix=np.rint(actual[:,0]*n-.5).astype(int); iz=np.rint(actual[:,2]*n-.5).astype(int); ii=ix+4*n*iz
    assert np.all((0<=ix)&(ix<4*n)&(0<=iz)&(iz<n)) and len(set(ii))==count and np.allclose(actual,exact_c[ii],atol=1e-9,rtol=0)
    log=(d/'solve.log').read_text()
    row={'nz':n}
    for f in ('k','omega'):
        exact=np.load(d/f'truth_{f}.npy',allow_pickle=False)[ii]
        a=read_scalar(d/str(end)/f,count); b=read_scalar(d/str(end//2)/f,count)
        v=re.findall(rf'^LB0_BOUND (\\d+) {f} (\\d+) (\\d+)$',log,re.M)
        assert [int(t) for t,_,_ in v]==list(range(1,end+1)) and all(int(c)==count for _,_,c in v)
        scale=np.linalg.norm(exact)
        row[f]=dict(error=float(np.linalg.norm(a-exact)/scale),late_drift=float(np.linalg.norm(a-b)/scale),final_modified=int(v[-1][1]),time_steps_modified=sum(int(k)>0 for _,k,_ in v),cells=count)
        assert np.isfinite(a).all() and np.isfinite(b).all()
    rows.append(row)
print(json.dumps(dict(grids=rows,gate=None if smoke else evaluate(rows)),allow_nan=False,indent=2))
''')
script=r'''#!/bin/bash
#$ -N L22_T11_layered_Lb0
#$ -q long
#$ -l h_rt=04:00:00,m_mem_free=4G
#$ -hard -l hostname=!(d24cepyc154*|d24cepyc159*|d24cepyc160*|d24cepyc161*|d24cepyc162*)
#$ -j y
#$ -o ROOT/scheduler.log
umask 077
root=ROOT
cd "$root" || exit 91
trap 'rc=$?; printf "%s\n" "$rc" > "$root/run.exitcode"' EXIT
module load openfoam/10.0/gcc/11.5.0 || exit 92
module load python/3.12.15 || exit 92
set -eo pipefail
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
export PYTHONPATH=/groups/kareem/[用户]/L22_6/L22_6_T11_private/preflight_v1/deps_v1
export FOAM_USER_APPBIN="$root/bin"
sha256sum -c SHA256SUMS || exit 3
mkdir "$FOAM_USER_APPBIN"
(cd solver && wmake) > compile.log 2>&1
solve_case() (
  cd "$1"
  blockMesh > blockMesh.log 2>&1
  checkMesh > checkMesh.log 2>&1
  grep -q 'Mesh OK' checkMesh.log
  postProcess -func writeCellCentres -time 0 > cellCentres.log 2>&1
  "$FOAM_USER_APPBIN/t11Lb0Foam" > solve.log 2>&1
  grep -q '^End$' solve.log
)
python3 build_lb0_cases.py smoke --smoke > build_smoke.log 2>&1
solve_case smoke/n16
python3 score_lb0.py smoke smoke > smoke_metrics.json
python3 build_lb0_cases.py cases > build_cases.log 2>&1
for n in 16 32 64 128; do
  solve_case "cases/n$n"
  printf 'T11_LB0_N %s\n' "$n"
done
python3 score_lb0.py cases > lb0_metrics.json
'''.replace('ROOT',str(r))
(r/'run_lb0.sh').write_text(script)
for f in r.glob('*.py'): compile(f.read_bytes(),str(f),'exec')
files=sorted(p for p in r.rglob('*') if p.is_file())
(r/'SHA256SUMS').write_text(''.join(hashlib.sha256(p.read_bytes()).hexdigest()+'  '+str(p.relative_to(r))+'\n' for p in files))
print(r, len(files))
