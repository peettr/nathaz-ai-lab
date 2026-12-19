"""Stage a fresh CRC L-b0 diagnostic. Does not compile, solve, or submit."""
import hashlib, re, sys
from pathlib import Path

parent=Path('/groups/kareem/[用户]/L22_6/L22_6_T11_private/layered')
old=parent/'lb0_20261130_01'
new=parent/'lb0_active_20261201_01'
sha=lambda x:hashlib.sha256(x).hexdigest()
def change(s,a,b):
    assert s.count(a)==1,a
    return s.replace(a,b)
raw=(old/'SHA256SUMS').read_bytes()
assert sha(raw)=='ec92591890dc23fa4d20b550cc8e1d0e42afd12e6a3f9f7eb71daaca6f0d9f3c'
files={}
for line in raw.decode().splitlines():
    digest,p=line.split('  ',1)
    b=(old/p).read_bytes(); assert sha(b)==digest,p
    if not p.startswith('EXPERIMENT_CARD'): files[p]=b.decode()
active=(parent/'la_active_20261201_01'/'generate_mms.py').read_bytes()
assert sha(active)=='990826e3a82c5218420029e84204ae2a9511777939b4fe4c091a7eed1e0be352'
source=active.decode()
old_module=files['generate_lb0_mms.py']
extra=old_module[old_module.index('def evaluate_lb0('):old_module.index("if __name__=='__main__':")]
assert extra.count('def lb0_flux(')==1
files['generate_mms.py']=source
anchor="if __name__=='__main__':"
files['generate_lb0_mms.py']=change(source,anchor,extra+anchor)
p='build_lb0_cases.py'
files[p]=change(files[p],'6000,15 if a.smoke else 3000','18000,15 if a.smoke else 6000')
p='score_lb0.py'
files[p]=change(files[p],'end=30 if smoke else 6000','end=30 if smoke else 18000')
files[p]=change(files[p],'str(end//2)','str(15 if smoke else 12000)')
p='solver/t11Lb0Foam.C'
files[p]=change(files[p],'        bound(f,dimensionedScalar("floor",f.dimensions(),small));','''        label nonfinite=0, first=-1;
        forAll(before,i)
        {
            if (!std::isfinite(before[i])) { if (first<0) first=i; ++nonfinite; }
        }
        if (nonfinite)
        {
            Info<< "LB0_NONFINITE " << runTime.timeIndex() << ' ' << f.name() << ' ' << nonfinite << ' ' << before.size() << " firstCell " << first << nl << Foam::endl;
            FatalErrorInFunction << "Non-finite before positivity bound" << exit(FatalError);
        }
        bound(f,dimensionedScalar("floor",f.dimensions(),small));
        forAll(before,i)
        {
            if (!std::isfinite(f[i]))
                FatalErrorInFunction << "Non-finite after positivity bound at step " << runTime.timeIndex() << " field " << f.name() << " cell " << i << exit(FatalError);
        }''')
# Validate every project-local compile dependency (all other includes come from OF10).
assert files['solver/Make/files'].split()[0]=='t11Lb0Foam.C'
for inc in re.findall(r'^\s*#\s*include\s*"([^"]+)"',files[p],re.M):
    path=old/'solver'/inc
    if path.is_file(): assert 'solver/'+inc in files,inc
    else: assert inc in {'fvCFD.H','IFstream.H','bound.H','setRootCase.H','createTime.H','createMesh.H'}, inc
p='run_lb0.sh'
s=files[p].replace(str(old),str(new)).replace('h_rt=04:00:00','h_rt=00:30:00').replace('L22_T11_layered_Lb0','L22_T11_active_Lb0')
s=change(s,'mkdir "$FOAM_USER_APPBIN"','python3 -B -c "import generate_lb0_mms, generate_mms, build_lb0_cases, grade_T11_v2, score_fields, check_lb_gate" || exit 3\nmkdir "$FOAM_USER_APPBIN"')
files[p]=s
for p,s in files.items():
    if p.endswith('.py'): compile(s,p,'exec')
if '--dry-run' not in sys.argv:
    new.mkdir(mode=0o700)
    for p,s in files.items():
        f=new/p; f.parent.mkdir(exist_ok=True,parents=True)
        with f.open('x') as w: w.write(s)
    with (new/'SHA256SUMS').open('x') as w:
        w.writelines(f'{sha((new/p).read_bytes())}  {p}\n' for p in sorted(files))
    print(new, len(files), sha((new/'SHA256SUMS').read_bytes()))
else:
    print('staging dry run OK:',len(files),'files')
