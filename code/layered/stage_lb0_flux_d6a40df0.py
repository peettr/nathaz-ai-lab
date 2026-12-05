from pathlib import Path
import hashlib, shutil, sys

new=Path('/groups/kareem/[用户]/L22_6/L22_6_T11_private/layered/lb0_active_flux_defect_20261201_01')
base=new.parent
old=base/'lb0_active_audit_20261201_02'
assert not new.exists()
source=(old/'solver/t11AuditFoam.C').read_text()
a=source.index('    auto audit =')
b=source.index('    audit(k,',a)
new.mkdir(mode=0o700)
(new/'solver/Make').mkdir(parents=True)
for name in ('files','options'):
    shutil.copyfile(old/'solver/Make'/name,new/'solver/Make'/name)
shutil.copyfile(old/'analytic_terms.py',new/'analytic_terms.py')
shutil.copyfile(sys.argv[1],new/'EXPERIMENT_CARD.md')
(new/'solver/t11AuditFoam.C').write_text(source[:a]+r'''
    auto audit = [&](volScalarField& f, const volScalarField& D,
                     const volScalarField& sink, const volScalarField& P, const volScalarField& src)
    {
        const scalarField exact(f.primitiveField());
        const volScalarField saved(IOobject(f.name(), "18000", mesh, IOobject::MUST_READ, IOobject::NO_WRITE, false), mesh);
        const scalarField actual(saved.primitiveField()-exact);
        IFstream tbl(runTime.constant()/(f.name()+"FluxExact"));
        scalarList q(tbl);
        const label xCount=(nx+1)*n;
        if(q.size()!=xCount+nx*(n+1)) FatalErrorInFunction << "bad flux table" << exit(FatalError);
        auto ref = [&](const vector& cf,const vector& sf) -> scalar
        {
            if (mag(sf.y())>mag(sf.x())+mag(sf.z())) return 0;
            const scalar x=cf.x()*n, z=cf.z()*n;
            if (mag(sf.x())>mag(sf.z()))
                return (sf.x()>0?1:-1)*q[std::lround(x)+(nx+1)*std::lround(z-0.5)];
            return (sf.z()>0?1:-1)*q[xCount+std::lround(x-0.5)+nx*std::lround(z)];
        };
        mesh.schemes().setFluxRequired(f.name());
        const fvScalarMatrix lap(fvm::laplacian(D,f));
        const auto faceFlux=lap.flux();
        scalarField di(mesh.nCells(),0), db(mesh.nCells(),0);
        scalar maxI=0, maxB=0, sumI=0, sumB=0, check=0;
        label nI=0, nB=0;
        const auto& area=mesh.magSf();
        auto err = [&](scalar v, scalar r) {
            if (!(std::isfinite(v)&&std::isfinite(r))) FatalErrorInFunction << "nonfinite flux" << exit(FatalError);
            return v-r;
        };
        forAll(faceFlux(),i)
        {
            scalar d=err(faceFlux()[i],ref(mesh.Cf()[i],mesh.Sf()[i]));
            di[mesh.owner()[i]]-=d;
            di[mesh.neighbour()[i]]+=d;
            const scalar e=d/area[i]; maxI=max(maxI,mag(e)); sumI+=sqr(e); ++nI;
        }
        forAll(faceFlux().boundaryField(),p)
        {
            if (mesh.boundaryMesh()[p].type()=="empty") continue;
            const auto& fl=faceFlux().boundaryField()[p];
            const auto& cs=mesh.boundaryMesh()[p].faceCells();
            forAll(fl,i)
            {
                const scalar d=err(fl[i],ref(mesh.Cf().boundaryField()[p][i],mesh.Sf().boundaryField()[p][i]));
                db[cs[i]]-=d;
                const scalar e=d/area.boundaryField()[p][i]; maxB=max(maxB,mag(e)); sumB+=sqr(e); ++nB;
            }
        }
        // Check sign of the OpenFOAM face flux versus assembled laplacian,
        // using exact-face divergence to reconstruct the discrete operator.
        scalarField num(mesh.nCells(),0);
        forAll(faceFlux(),i) {num[mesh.owner()[i]]+=faceFlux()[i]; num[mesh.neighbour()[i]]-=faceFlux()[i];}
        forAll(faceFlux().boundaryField(),p)
        {
            if(mesh.boundaryMesh()[p].type()=="empty") continue;
            const auto& fl=faceFlux().boundaryField()[p];
            const auto& cs=mesh.boundaryMesh()[p].faceCells();
            forAll(fl,i) num[cs[i]]+=fl[i];
        }
        const auto dl=fvc::laplacian(D,f);
        forAll(num,i) check=max(check,mag(num[i]/mesh.V()[i]-dl()[i]));
        if(check>1e-6) FatalErrorInFunction << "flux assembly mismatch " << check << exit(FatalError);
        fvScalarMatrix ma(fvm::div(phi,f)-fvm::laplacian(D,f)+fvm::Sp(sink,f)==P+src);
        const scalarField rr(ma.residual()()); // b - A*f_exact
        const scalarField baseRhs(ma.source()-rr);
        dictionary ctl;
        ctl.add("solver",word("PBiCGStab")); ctl.add("preconditioner",word("DILU"));
        ctl.add("tolerance",scalar(1e-12)); ctl.add("relTol",scalar(0)); ctl.add("maxIter",label(15000));
        auto response=[&](const scalarField& inc)
        {
            f.primitiveFieldRef()=exact;
            ma.source()=baseRhs+inc;
            const auto perf=ma.solve(ctl);
            if(!perf.converged()) FatalErrorInFunction << "defect solve not converged" << exit(FatalError);
            scalarField e(f.primitiveField()-exact);
            forAll(e,i) if(!std::isfinite(e[i])) FatalErrorInFunction << "nonfinite defect solution" << exit(FatalError);
            return e;
        };
        const auto ei=response(-di), eb=response(-db), ef=response(rr);
        const scalarField es(ei+eb), remainder(ef-es), drift(ef-actual);
        auto dot = [&](const scalarField& a,const scalarField& b) {
            scalar d=0; forAll(a,i) d+=mesh.V()[i]*a[i]*b[i]; return d;
        };
        const scalar denom=Foam::sqrt(dot(exact,exact));
        auto norm=[&](const scalarField& a) {return Foam::sqrt(dot(a,a))/denom;};
        scalar ni=norm(ei),nb=norm(eb);
        Info<< "RESULT " << f.name() << ' ' << Foam::sqrt(sumI/nI) << ' ' << Foam::sqrt(sumB/nB)
            << ' ' << maxI << ' ' << maxB << ' ' << check << ' ' << ni << ' ' << nb
            << ' ' << norm(es) << ' ' << (ni>0&&nb>0?dot(ei,eb)/(sqr(denom)*ni*nb):0)
            << ' ' << norm(ef) << ' ' << norm(remainder) << ' ' << norm(actual) << ' ' << norm(drift) << nl;
        f.primitiveFieldRef()=exact;
    };
'''+source[b:])
(new/'face_tables.py').write_text('''from pathlib import Path
import sys
import numpy as np
from analytic_terms import evaluate_lb0, primitive
n=int(sys.argv[1]); dst=Path(sys.argv[2]); h=1/n
# 4-point Gauss-Legendre average over a face, 0.01 m extrusion depth.
nodes,weights=np.polynomial.legendre.leggauss(4)
x0,z0=np.meshgrid(np.arange(4*n+1)*h,(np.arange(n)+.5)*h)
x1,z1=np.meshgrid((np.arange(4*n)+.5)*h,np.arange(n+1)*h)
for name,field,D in [('k',2,'Dk'),('omega',3,'Do')]:
    parts=[]
    for axis,x,z in [(0,x0,z0),(1,x1,z1)]:
        acc=np.zeros_like(x)
        for s,w in zip(nodes,weights):
            xx=x+(s*h/2 if axis==1 else 0)
            zz=z+(s*h/2 if axis==0 else 0)
            acc+=w*evaluate_lb0(xx,zz)[D]*primitive()(xx,zz)[field][axis+1]
        parts.append((acc*h*.01/2).ravel())
    q=np.concatenate(parts)
    assert np.all(np.isfinite(q))
    with (dst/(name+'FluxExact')).open('x') as f:
        f.write(f'{len(q)}\\n(\\n'); np.savetxt(f,q,fmt='%.17g'); f.write(')\\n')
''')
(new/'summarize.py').write_text('''import json
from pathlib import Path
keys="internal_flux_rms boundary_flux_rms internal_flux_max boundary_flux_max reconstruction_linf e_internal e_boundary e_diffusion cosine e_root e_nondiffusion e_saved e_root_minus_saved".split()
rows=[]
for n in (64,128,256):
    for l in Path(f'audit_n{n}.log').read_text().splitlines():
        if l.startswith('RESULT '):
            _,field,*v=l.split(); rows.append(dict(n=n,field=field,**dict(zip(keys,map(float,v),strict=True))))
assert len(rows)==6
print(json.dumps(rows,indent=2,allow_nan=False))
''')
(new/'run_audit.sh').write_text(f'''#!/bin/bash
#$ -N L22_T11_Lb0_flux_defect
#$ -q long
#$ -l h_rt=00:30:00,m_mem_free=8G
#$ -hard -l hostname=!(d24cepyc154*|d24cepyc159*|d24cepyc160*|d24cepyc161*|d24cepyc162*)
#$ -j y
#$ -o {new}/scheduler.log
umask 077
root={new}
cd "$root" || exit 91
trap 'rc=$?; printf "%s\\n" "$rc" > "$root/run.exitcode"' EXIT
module load openfoam/10.0/gcc/11.5.0 || exit 92
module load python/3.12.15 || exit 92
set -eo pipefail
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
export PYTHONPATH=/groups/kareem/[用户]/L22_6/L22_6_T11_private/preflight_v1/deps_v1
export FOAM_USER_APPBIN="$root/bin"
sha256sum -c SHA256SUMS || exit 3
python3 -B -c 'import analytic_terms' || exit 3
mkdir "$FOAM_USER_APPBIN"
(cd solver && wmake) > compile.log 2>&1
mkdir cases
for n in 64 128 256; do
  src={base}/lb0_active_20261201_01/cases/n$n
  if [[ $n == 256 ]]; then src={base}/lb0_active_n256_20261201_01/cases/n256; fi
  dst="$root/cases/n$n"
  mkdir -p "$dst/constant"
  cp -r "$src/0" "$src/system" "$dst/"
  cp -r "$src/constant/." "$dst/constant/"
  mkdir "$dst/18000"
  for field in k omega; do
    if [[ -f "$src/18000/$field" ]]; then ln -s "$src/18000/$field" "$dst/18000/$field"; else ln -s "$src/18000/$field.gz" "$dst/18000/$field.gz"; fi
  done
  python3 -B face_tables.py "$n" "$dst/constant"
  (cd "$dst" && "$FOAM_USER_APPBIN/t11AuditFoam") > "audit_n$n.log" 2>&1
  grep -q '^End$' "audit_n$n.log"
  printf 'T11_AUDIT_N %s\\n' "$n"
done
python3 -B summarize.py > flux_defect.tmp
mv flux_defect.tmp flux_defect.json
''')
files=sorted(p for p in new.rglob('*') if p.is_file())
(new/'SHA256SUMS').write_text(''.join(f'{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.relative_to(new)}\n' for p in files))
print(new)
