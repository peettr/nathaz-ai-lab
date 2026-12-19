from pathlib import Path as P
import hashlib,json,tarfile,shutil,sys,difflib
here=P(__file__).resolve().parent
base=here.parents[1]; old=base.parent/'C38.2_caseC/run_20261128_2141_v7'; pay=here/'payload';pay.mkdir(exist_ok=True)
sys.path.insert(0,str(base)); from build_production_reference import prepare
from production_gate import sha
a=here/'v7_source.tar.gz';assert sha(a)=='88ac44d3005dde28267a18f40fe6d5f5071105719ead40ca12509a5c492204d0'
with tarfile.open(a) as t:t.extractall(here/'source',members=[m for m in t.getmembers() if m.name.startswith('core/cfd_core/FluidX3D/')],filter='data')
solver=here/'source/core/cfd_core/FluidX3D'; src=solver/'src'
original=json.loads((old/'payload/source_hashes.json').read_text()); originals={p.relative_to(here/'source').as_posix():sha(p) for p in solver.rglob('*') if p.is_file()}; assert all(original.get(k)==h for k,h in originals.items())
s=src/'setup.cpp'; oldtext=s.read_text(); new=(base/'FluidX3D/src/setup.production_candidate.cpp').read_text(); assert 'std::system("python3 production_gate.py")' in new
s.write_text(new);shutil.copy2(base/'FluidX3D/src/closed_solid_voxel.hpp',src)
with (src/'defines.hpp').open('a') as f:f.write('\n#define LUW_CLOSED_SOLID_VOXEL\n#define LUW_CASEC_KEEP_FLAT_FILL\n')
(here/'SETUP_V7_TO_CURRENT.diff').write_text(''.join(difflib.unified_diff(oldtext.splitlines(True),new.splitlines(True),'v7-frozen','v2-production')))
with tarfile.open(pay/'source.tar.gz','w:gz') as z:z.add(solver,arcname='FluidX3D')
files={p.relative_to(solver.parent).as_posix():sha(p) for p in solver.rglob('*') if p.is_file()}
inv=json.loads((base/'REFERENCE_PACKAGING_INVENTORY_1130.json').read_text()); manifest={'cases':{},'source_sha':sha(pay/'source.tar.gz'),'source_files':files}
for c in ('0D','1D','2D'):
 d=here/f'caseC_{c}';shutil.copytree(base/f'decks_frozen/C_{c}',d);cfg=prepare('C_'+c,inv,d)
 for n in ('production_gate.py','validate_geometry.py','audit_voxels.py'):shutil.copy2(base/n,d)
 shutil.copy2(old/f'payload/{d.name}_points.csv',d/'points.csv')
 with tarfile.open(pay/(d.name+'.tar.gz'),'w:gz') as z:z.add(d,arcname=d.name)
 manifest['cases'][c]={'sha':sha(pay/(d.name+'.tar.gz')),'inputs':{p.relative_to(d).as_posix():sha(p) for p in d.rglob('*') if p.is_file()}}
(pay/'MANIFEST.json').write_text(json.dumps(manifest,indent=2))
for n in ('v4_alignment.py','extract_caseC.py'):shutil.copy2(old/n,pay)
