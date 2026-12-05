"""CRC only: stage read-only, hash-pinned direct solver instrumentation in a new directory."""
from pathlib import Path
import argparse,hashlib,shutil

HASHES={
 't11DirectFoam.C':'50e94eb176dee24a120d804714b97be110a3cf3b6428c7d00b22d770feff0f44',
 'UEqn.H':'fca12822d379ff6a67775ce782e35b4ad63560413376463d143ac30a6b229995',
 't11DirectSSTBase.C':'e57f4c75adfdd7e80427f217aa3e4c846916cd1b94a1445cc41254e6c9275b58',
}
def replace(s,old,new):
    if s.count(old)!=1: raise ValueError(f'non-unique patch anchor {old}')
    return s.replace(old,new)

p=argparse.ArgumentParser(); p.add_argument('source',type=Path); p.add_argument('dest',type=Path); a=p.parse_args()
assert not a.dest.exists()
texts={}
for fn,digest in HASHES.items():
    b=(a.source/fn).read_bytes(); assert hashlib.sha256(b).hexdigest()==digest,fn
    texts[fn]=b.decode()
s=texts['t11DirectFoam.C']; u=texts['UEqn.H'].split('    UEqn.relax();')[0]
assert 'tUEqn.ref()' in u
s=replace(s,'#include "fvCFD.H"','#include <cstdlib>\n#include "fvCFD.H"')
s=replace(s,'    turbulence->validate();','''    turbulence->validate();
    if (std::getenv("T11_ANALYTIC_RESIDUAL"))
    {
        // Use initialized fields, no SIMPLE correction and no relaxation.
        phi = fvc::flux(U);
'''+u+'''
        tmp<fvVectorMatrix> fullU(UEqn == -fvc::grad(p));
        const vectorField r(fullU().residual());
        const scalarField& v = mesh.V();
        Info<< "T11_RES continuity " << sqrt(gSum(v*sqr(fvc::div(phi)().primitiveField()))/gSum(v)) << nl;
        Info<< "T11_RES U " << sqrt(gSum(magSqr(r)/v)/gSum(v)) << nl;
        turbulence->correct();
        return 0;
    }''')
t=texts['t11DirectSSTBase.C']; t='#include <cstdlib>\n'+t
for label,f in [('omega','omega_'),('k','k_')]:
    eq=label+'Eqn'; indent='        ' if label=='omega' else '    '
    old='\n'+indent+eq+'.ref().relax();'
    diag='''
    if (std::getenv("T11_ANALYTIC_RESIDUAL"))
    {
        const scalarField r(EQ().residual());
        const scalarField& v = this->mesh_.V();
        Info<< "T11_RES LABEL " << sqrt(gSum(sqr(r)/v)/gSum(v)) << nl;
    }
    else
    {
'''.replace('EQ',eq).replace('LABEL',label)
    t=replace(t,old,diag+old)
    old='\n'+indent+'fvConstraints.constrain('+f+');\n'+indent+'bound('+f+', this->'+label+'Min_);'
    t=replace(t,old,old[:old.rindex('\n')]+f'''
        const scalarField before({f}.primitiveField());
        bound({f}, this->{label}Min_);
        const scalarField& after = {f}.primitiveField();
        label modified = 0;
        forAll(before, celli) if (before[celli] != after[celli]) ++modified;
        Info<< "T11_BOUND {label} " << modified << " " << before.size() << nl;
    }}''')
shutil.copytree(a.source,a.dest,ignore=shutil.ignore_patterns('linux*','*.dep'))
(a.dest/'t11DirectFoam.C').write_text(s)
(a.dest/'t11DirectSSTBase.C').write_text(t)
(a.dest/'Make'/'files').write_text('t11DirectFoam.C\n\nEXE = $(FOAM_USER_APPBIN)/t11DiagnosticFoam\n')
print('Staged residual and bounding instrumentation; compile and runtime checks still required.')
