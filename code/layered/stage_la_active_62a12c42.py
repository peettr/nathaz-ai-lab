"""Stage L-a only on CRC; never submit or run the solver here."""
import hashlib
from pathlib import Path
import re
import shutil
import sys

base = Path('/groups/kareem/[用户]/L22_6/L22_6_T11_private/layered')
old = base/'la_20261130_02'
new = base/'la_active_20261201_01'
expected_manifest = sys.argv[1]
sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
assert sha(old/'SHA256SUMS') == expected_manifest
files = []
for line in (old/'SHA256SUMS').read_text().splitlines():
    h, name = line.split(maxsplit=1)
    assert sha(old/name) == h, name
    files.append(name)
assert len(files) == len(set(files)) == 17
patches = {}
def edit(name, a, b):
    text = patches.get(name, (old/name).read_text())
    assert text.count(a) == 1, (name,a)
    patches[name] = text.replace(a,b,1)
edit('generate_mms.py', "return 2*z+sp.Rational('0.8')*z*z-sp.Rational('0.90')*T*z*(1-z)*E", "return 2*z+sp.Rational('1.2')*z*z-T*z*(1-z)*E")
for name in ['generate_mms.py']:
    text = patches[name]
    assert text.count("sp.Rational('0.08')" ) == 4
    patches[name] = text.replace("sp.tanh((x-1)/sp.Rational('0.08'))", "sp.tanh((x-1)/sp.Rational('0.24'))")
edit('generate_mms.py', '    fs=[sp.diff(psi,z),-sp.diff(psi,x),.002+4.2*(.045*(1-sp.exp(-2.5*z))+.10*z*z),.18+.8*(5*z+10*z*z)]', '''    r=sp.Rational
    amp,slope,floor,depth,width,height,zw,ks=map(r,('0.818252561764987','3.3339632312829384','0.06730005211149442','0.7562591073740614','0.3919877370921196','0.2248665305246333','0.10027759878677824','0.4877939351498324'))
    o=floor+(amp+slope*z)*z*(1-depth*sp.exp(-((x-r('1.10'))/width)**2-((z-height)/zw)**2))
    k=ks*(.002+4.2*(.045*(1-sp.exp(-2.5*z))+.10*z*z))
    fs=[sp.diff(psi,z),-sp.diff(psi,x),k,o]''')
edit('build_la.py', "f'writeInterval {steps//2};'", "f'writeInterval {30 if steps == 30 else 6000};'")
edit('build_la.py', '30 if smoke else 6000','30 if smoke else 18000')
edit('score_la.py','u,p=load(steps); up,pp=load(steps//2)','u,p=load(steps); up,pp=load(steps if steps==30 else 12000)')
edit('score_la.py','30 if smoke else 6000','30 if smoke else 18000')
edit('direct/t11DirectFoam.C','#include <cstdlib>','#include <cstdlib>\n#include <cmath>')
edit('direct/t11DirectFoam.C','        runTime.write();','''        forAll(U, celli)
        {
            const vector& u = U[celli];
            if (!std::isfinite(u.x()) || !std::isfinite(u.y()) ||
                !std::isfinite(u.z()) || !std::isfinite(p[celli]))
            {
                FatalErrorInFunction << "T11 non-finite U/p at step "
                    << runTime.timeName() << " cell " << celli << abort(FatalError);
            }
        }
        runTime.write();''')
r = (old/'run_la.sh').read_text()
assert r.count(str(old)) == 2 and r.count('04:00:00') == 1
patches['run_la.sh'] = r.replace(str(old),str(new)).replace('04:00:00','00:30:00').replace('L22_T11_layered_La','L22_T11_La_active').replace('export FOAM_USER_APPBIN', 'export FOAM_SIGFPE=true\nexport FOAM_USER_APPBIN').replace('mkdir "$FOAM_USER_APPBIN"','python3 -c "import generate_mms, build_la, score_la" || exit 3\nmkdir "$FOAM_USER_APPBIN"')
new.mkdir(mode=0o700)
for name in files:
    dest = new/name
    dest.parent.mkdir(parents=True,exist_ok=True)
    if name in patches:
        dest.write_text(patches[name]); dest.chmod((old/name).stat().st_mode & 0o777)
    else:
        shutil.copy2(old/name,dest)
for tu in (new/'direct/Make/files').read_text().splitlines():
    if tu.strip().endswith('.C'): assert 'direct/'+tu.strip() in files, tu
for src in [n for n in files if n.startswith('direct/') and n.endswith(('.C','.H'))]:
    for name in re.findall(r'^\s*#\s*include\s*"([^"]+)"', (new/src).read_text(), re.M):
        if (old/'direct'/name).exists() or name.startswith('t11Direct'):
            assert 'direct/'+name in files and (new/'direct'/name).is_file(), name
assert all('direct/Make/'+n in files for n in ['files','options'])
(new/'SHA256SUMS').write_text(''.join(f'{sha(new/n)}  {n}\n' for n in files)+'')
print(new, len(files), sha(new/'SHA256SUMS'))
