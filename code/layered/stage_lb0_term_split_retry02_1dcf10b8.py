from pathlib import Path
import hashlib, shutil, sys, re

base = Path('/groups/kareem/[用户]/L22_6/L22_6_T11_private/layered')
old = base/'lb0_active_term_split_20261201_01'
new = base/'lb0_active_term_split_20261201_02'
src = base/'lb0_active_n256_steady_20261201_01/cases/n256'

def swap(s, a, b):
    if s.count(a) != 1:
        raise ValueError(f'nonunique anchor: {a}')
    return s.replace(a, b)

def read_checked(p, h):
    data = p.read_bytes()
    if hashlib.sha256(data).hexdigest() != h:
        raise ValueError(f'source hash mismatch: {p}')
    return data.decode()

cpp = read_checked(old/'solver/t11AuditFoam.C','8832cd016758955d30a97170a024d498baadcb5266bbcfb1f8c6b6b312a144ca')
for field in ('k','omega'):
    cpp = swap(cpp, f'IOobject("{field}",runTime.timeName()', f'IOobject("{field}","0"')
cpp = swap(cpp, 'IOobject(f.name(), "18000",', 'IOobject(f.name(), "72000",')
cpp = swap(cpp, 'const scalarField actual(saved.primitiveField()-exact);', '''const scalarField actual(saved.primitiveField()-exact);
        scalar sn=0, sd=0;
        forAll(actual,i) {sn+=mesh.V()[i]*sqr(actual[i]); sd+=mesh.V()[i]*sqr(exact[i]);}
        const scalar observed=Foam::sqrt(sn/sd);
        const scalar expected=f.name()=="k" ? 6.672e-5 : 1.544e-5;
        if (!(std::isfinite(observed) && observed>0 && mag(observed/expected-1)<1e-3))
            FatalErrorInFunction << "baseline field mismatch " << f.name() << ' ' << observed << exit(FatalError);
        Info << "BASELINE_CHECK " << f.name() << ' ' << observed << nl;''')
run = read_checked(old/'run_audit.sh','a8f9ceac9ac9993125a7bb2ba6d3b5774e0a78ab214b5a4375318b14e70bae2d')
head, _ = run.split('mkdir cases\n', 1)
head = head.replace(str(old),str(new)).replace('L22_T11_Lb0_term_split','L22_T11_Lb0_term_split_n256_fix')
head = swap(head, 'mkdir "$FOAM_USER_APPBIN"', f'python3 -B verify_field_pair.py {src} || exit 3\nmkdir "$FOAM_USER_APPBIN"')
run = head + f'''mkdir cases
src={src}
dst="$root/cases/n256"
mkdir -p "$dst/constant" "$dst/72000"
cp -r "$src/0" "$src/system" "$dst/"
cp -r "$src/constant/." "$dst/constant/"
cp -r "$src/72000/k" "$src/72000/omega" "$dst/72000/"
cp start_at_exact.controlDict "$dst/system/controlDict"
python3 -B verify_field_pair.py "$dst" || exit 3
python3 -B face_tables.py 256 "$dst/constant"
(cd "$dst" && "$FOAM_USER_APPBIN/t11AuditFoam") > audit_n256.log 2>&1
grep -q '^End$' audit_n256.log
python3 -B summarize.py > term_split_n256.tmp
mv term_split_n256.tmp term_split_n256.json
'''
summary = read_checked(old/'summarize.py','b1c027f7090adf2cb51b7fa6597e9bb4cf44c0d1a6798ab084de8b6b3b079d03')
summary = swap(summary, 'for n in (64,128,256):', 'for n in (256,):')
summary = swap(summary, 'root_minus_saved=v[12]', 'saved_error=v[11],root_minus_saved=v[12]')
control = (src/'system/controlDict').read_text()
control = swap(control,'startTime 18000;', 'startTime 0;')
verify = r'''from pathlib import Path
import re, sys
import numpy as np
root = Path(sys.argv[1])

def field(p):
    data = p.read_bytes()
    m = re.search(rb'\binternalField\s+nonuniform\s+List<scalar>\s+(\d+)\s*\(\s*(.*?)\s*\)\s*;', data, re.S)
    if m is None or int(m[1]) != 262144:
        raise ValueError(f'wrong internalField: {p}')
    a = np.fromstring(m[2].decode('ascii'), sep=' ')
    if a.size != 262144 or not np.isfinite(a).all():
        raise ValueError(f'bad cell values: {p}')
    return a

for name, target in [('k', 6.672e-5), ('omega', 1.544e-5)]:
    a, b = root/'0'/name, root/'72000'/name
    if a.samefile(b):
        raise ValueError(f'exact field and solution alias: {name}')
    x, y = field(a), field(b)
    err = np.linalg.norm(y-x)/np.linalg.norm(x)
    if not (np.isfinite(err) and err > 0 and abs(err/target-1) < 1e-3):
        raise ValueError(f'{name}: invalid baseline error {err:.16g}; expected near {target:.16g}')
    print(f'BASELINE_CHECK {name} {err:.16g}')
'''
for name, text in {'summarize.py': summary, 'verify_field_pair.py': verify}.items():
    compile(text, name, 'exec')
if sys.argv[1] == '--show':
    print('Validated staging inputs and anchors; no files written')
    sys.exit(0)
if not new.is_dir() or {p.name for p in new.iterdir()} != {'bootstrap'}:
    raise ValueError(f'expected fresh bootstrap-only root: {new}')
(new/'solver/Make').mkdir(parents=True)
for name in ('solver/Make/files','solver/Make/options','analytic_terms.py','face_tables.py'):
    shutil.copyfile(old/name,new/name)
shutil.copyfile(sys.argv[1],new/'EXPERIMENT_CARD.md')
for name,text in {'solver/t11AuditFoam.C':cpp,'run_audit.sh':run,'start_at_exact.controlDict':control,'summarize.py':summary,'verify_field_pair.py':verify}.items():
    (new/name).write_text(text)
files=sorted(p for p in new.rglob('*') if p.is_file())
(new/'SHA256SUMS').write_text(''.join(f'{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.relative_to(new)}\n' for p in files))
print(new)
