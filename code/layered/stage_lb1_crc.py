"""Stage a fail-closed, single-factor L-b1 variant on CRC only."""
from pathlib import Path
import hashlib, re, shutil, sys
parent = Path('/groups/kareem/[用户]/L22_6/L22_6_T11_private/layered')
base = parent/'lb0_20261130_01'
r = parent/'lb1_20261130_01'

def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()

def once(s,a,b):
    if s.count(a)!=1: raise ValueError(f'non-unique anchor: {a}')
    return s.replace(a,b)

for line in (base/'SHA256SUMS').read_text().splitlines():
    h, f = line.split('  ',1)
    assert sha(base/f)==h, f
card = Path(sys.argv[1])
assert card.is_file() and 'CO-8e845fcd' in card.read_text()
r.mkdir(mode=0o700)
shutil.copyfile(card,r/'EXPERIMENT_CARD_lb1.md')
for f in ('build_cases.py','generate_lb0_mms.py','generate_mms.py','check_lb_gate.py','grade_T11_v2.py','score_fields.py'):
    shutil.copyfile(base/f,r/f)
(r/'solver/Make').mkdir(parents=True)
for f in ('files','options'):
    (r/'solver/Make'/f).write_text((base/'solver/Make'/f).read_text().replace('t11Lb0Foam','t11Lb1Foam'))
b=(base/'build_lb0_cases.py').read_text().replace('t11Lb0Foam','t11Lb1Foam')
b=once(b,"FIELDS = {", "FIELDS = {'F1': '0 0 0 0 0 0 0', 'nutRef': '0 2 -1 0 0 0 0', 'strainRef': '0 0 -2 0 0 0 0', 'omegaRef': '0 0 -1 0 0 0 0', ")
b=once(b,'    for f, dims in FIELDS.items():','''    for v in (centers,*edge.values()):
        v['nutRef']=v['k']/v['omega']
        v['strainRef']=v['Pk']/v['nutRef']
        v['omegaRef']=v['omega']
    for f, dims in FIELDS.items():''')
b=once(b,"    replace_one(root/'system'/'controlDict',r'writeInterval \\d+;',f'writeInterval {write_every};')", "    replace_one(root/'system'/'controlDict',r'writeInterval \\d+;',f'writeInterval {write_every};')")
b=once(b,'30 if a.smoke else 6000,15 if a.smoke else 3000','30 if a.smoke else 18000,15 if a.smoke else 6000')
(r/'build_lb1_cases.py').write_text(b)
s=(base/'solver/t11Lb0Foam.C').read_text().replace('LB0_','LB1_')
s=once(s,'    while (runTime.loop())\n    {','''    const auto f1Ref=coef("F1"), nutRef=coef("nutRef"), strainRef=coef("strainRef"), omegaRef=coef("omegaRef");
    volScalarField f1(IOobject("F1live",runTime.timeName(),mesh,IOobject::NO_READ,IOobject::NO_WRITE),f1Ref());
    while (runTime.loop())
    {
        const auto tk=fvc::grad(k);
        const auto to=fvc::grad(omega);
        forAll(f1,i)
        {
            const scalar d=Foam::max(mesh.C()[i].z(),scalar(1e-12));
            const scalar o=omega[i];
            const scalar cd=Foam::max(2*.856*(tk()[i]&to()[i])/o,scalar(1e-10));
            const scalar arg=Foam::min(Foam::min(Foam::max(Foam::sqrt(k[i])/(.09*o*d),500*1.5e-5/(d*d*o)),4*.856*k[i]/(cd*d*d)),scalar(10));
            f1[i]=std::tanh(arg*arg*arg*arg);
        }
        // Analytic face values on the prescribed boundaries remain unchanged.
        const volScalarField df(f1-f1Ref());
        const auto dk1=Dk()+(.85-1.0)*nutRef()*df;
        const auto do1=Do()+(.5-.856)*nutRef()*df;
        const auto so1=so()+(.075-.0828)*omegaRef()*df;
        const auto po1=po()+(5.0/9-.44)*strainRef()*df;
        if (runTime.timeIndex()==1) Info<< "LB1_F1 " << gMin(f1.primitiveField()) << ' ' << gMax(f1.primitiveField()) << nl;''')
s=once(s,'fvm::laplacian(Dk(),k)','fvm::laplacian(dk1(),k)')
s=once(s,'fvm::laplacian(Do(),omega)+fvm::Sp(so(),omega)==po()+So()','fvm::laplacian(do1(),omega)+fvm::Sp(so1(),omega)==po1()+So()')
(r/'solver/t11Lb1Foam.C').write_text(s)
s=(base/'score_lb0.py').read_text().replace('LB0_BOUND','LB1_BOUND')
s=once(s,'30 if smoke else 6000','30 if smoke else 18000')
s=once(s,'d/str(end//2)/f','d/str(15 if smoke else 12000)/f')
s=once(s,"    row={'nz':n}","    assert re.search(r'^LB1_F1 [^\\n]+$',log,re.M), 'missing live F1 evidence'\n    row={'nz':n}")
(r/'score_lb1.py').write_text(s)
s=(base/'run_lb0.sh').read_text().replace(str(base),str(r)).replace('lb0','lb1').replace('Lb0','Lb1').replace('LB0','LB1')
s=once(s,'hostname=!(d24cepyc154*|d24cepyc159*|d24cepyc160*|d24cepyc161*|d24cepyc162*)','hostname=!d24cepyc154*&!d24cepyc159*&!d24cepyc160*&!d24cepyc161*&!d24cepyc162*')
s=once(s,'sha256sum -c SHA256SUMS || exit 3','sha256sum -c SHA256SUMS || exit 3\npython3 -c "import generate_mms, generate_lb0_mms, build_lb1_cases, check_lb_gate, grade_T11_v2, score_fields" || exit 3')
(r/'run_lb1.sh').write_text(s)
for f in r.glob('*.py'): compile(f.read_bytes(),str(f),'exec')
local=set(p.name for p in (r/'solver').iterdir() if p.is_file())
assert local=={'t11Lb1Foam.C'}
assert set(re.findall(r'^\s*#include "([^"]+)"', (r/'solver/t11Lb1Foam.C').read_text(),re.M))=={'fvCFD.H','IFstream.H','bound.H','setRootCase.H','createTime.H','createMesh.H'}
files=sorted(p for p in r.rglob('*') if p.is_file())
(r/'SHA256SUMS').write_text(''.join(f'{sha(p)}  {p.relative_to(r)}\n' for p in files))
print(r, len(files), sha(r/'SHA256SUMS'))
