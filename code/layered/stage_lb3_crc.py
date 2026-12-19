"""Stage the CRC-only L-b3 package, preserving L-b2."""
import hashlib
from pathlib import Path

parent = Path('/groups/kareem/[用户]/L22_6/L22_6_T11_private/layered')
base, root = (parent / f'lb{i}_20261130_01' for i in (2, 3))
sha = lambda b: hashlib.sha256(b).hexdigest()

def once(s, a, b):
    assert s.count(a) == 1, a
    return s.replace(a, b)

manifest = (base/'SHA256SUMS').read_bytes()
assert sha(manifest) == 'b536c79e5a6aa2784140414d0c4f9ae24ed46d07426f84276dbd6555b95d0698'
assert sha((base/'lb2_metrics.json').read_bytes()) == 'c90e6452405946da1cec95db07b8c4b9d75887e87e9b779dd5935063be08086b'
files = {}
for line in manifest.decode().splitlines():
    digest, name = line.split('  ',1)
    b = (base/name).read_bytes()
    assert sha(b) == digest, name
    if name.startswith('EXPERIMENT_CARD'):
        continue
    out = name.replace('lb2','lb3').replace('Lb2','Lb3')
    s = b.decode().replace('lb2','lb3').replace('Lb2','Lb3').replace('LB2','LB3')
    if name == 'generate_lb0_mms.py':
        start = s.index('def evaluate_lb0(')
        prefix, t = s[:start], s[start:]
        t = once(t, '    nut=K/O\n', '    s2=2*ux**2+2*wz**2+(uz+wx)**2\n    f2=((2*a).mx(b).mn(100.)**2).tanh()\n    nut=.31*K/(.31*O).mx(f2*(s2.mx(1e-30)**.5))\n')
        t = once(t, '    s2=2*ux**2+2*wz**2+(uz+wx)**2\n    adv=', '    adv=')
        t = once(t, 'CDref=(1-f1.v)*cd.v)', 'CDref=(1-f1.v)*cd.v, nutRef=nut.v, strainRef=s2.v)')
        s = prefix+t
    if name == 'build_lb2_cases.py':
        s = once(s, "        v['nutRef']=v['k']/v['omega']\n        v['strainRef']=v['Pk']/v['nutRef']\n", '')
    if name == 'solver/t11Lb2Foam.C':
        s = once(s, '        forAll(f1,i)', '''        volScalarField nutLive(IOobject("nutLive",runTime.timeName(),mesh,IOobject::NO_READ,IOobject::NO_WRITE),nutRef());
        label active=0;
        forAll(f1,i)''')
        s = once(s, '            f1[i]=std::tanh(arg*arg*arg*arg);', '''            f1[i]=std::tanh(arg*arg*arg*arg);
            const scalar a2=Foam::min(Foam::max(2*Foam::sqrt(k[i])/(.09*o*d),500*1.5e-5/(d*d*o)),scalar(100));
            const scalar shear=std::tanh(a2*a2)*Foam::sqrt(Foam::max(strainRef()[i],scalar(1e-30)));
            if (shear>.31*o) ++active;
            nutLive[i]=.31*k[i]/Foam::max(.31*o,shear);''')
        s = once(s, '''        const auto dk1=Dk()+(.85-1.0)*nutRef()*df;
        const auto do1=Do()+(.5-.856)*nutRef()*df;''', '''        const volScalarField dn(nutLive-nutRef());
        const auto dk1=Dk()+(.85-1.0)*nutRef()*df+dn*(scalar(1)+(.85-1.0)*f1);
        const auto do1=Do()+(.5-.856)*nutRef()*df+dn*(scalar(.856)+(.5-.856)*f1);
        if (runTime.timeIndex()==1 || runTime.writeTime()) Info<< "LB3_NUT_ACTIVE " << runTime.timeIndex() << ' ' << active << ' ' << mesh.nCells() << nl;''')
        s = once(s, '==pk()+Sk());','==pk()+dn*strainRef()+Sk());')
    if name == 'score_lb2.py':
        s = once(s, "    row={'nz':n}", "    nut_rows=re.findall(r'^LB3_NUT_ACTIVE (\\d+) (\\d+) (\\d+)$',log,re.M)\n    assert nut_rows and all(0 <= int(a) <= int(b) for _,a,b in nut_rows) and int(nut_rows[0][1])>0, 'missing active viscosity-limiter evidence'\n    row={'nz':n, 'nut_limiter': [list(map(int,r)) for r in nut_rows]}")
    if out.endswith('.py'):
        compile(s,out,'exec')
    files[out] = s.encode()
assert {'solver/Make/files','solver/Make/options','solver/t11Lb3Foam.C'} <= files.keys()
root.mkdir(mode=0o700)
for name,b in files.items():
    p=root/name
    p.parent.mkdir(parents=True,exist_ok=True)
    with p.open('xb') as f:
        f.write(b)
with (root/'SHA256SUMS').open('x') as f:
    f.writelines(f'{sha(b)}  {name}\n' for name,b in sorted(files.items()))
print(root,len(files),sha((root/'SHA256SUMS').read_bytes()))
