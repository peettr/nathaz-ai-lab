from pathlib import Path as P
import shutil, json, hashlib, zipfile, tarfile, sys, difflib, csv, io, os
R=P('./24_Urban_Wind_LBM/06_Logs/voxfix_rerun_20261130_0837'); A=R/'batch23_f73ef7e0'/'v2'; A.mkdir(exist_ok=True); H=P(__file__).parent; Q=H/'payload'; Q.mkdir(exist_ok=True)
sys.dont_write_bytecode=True;sys.path.insert(0,str(R));from build_production_reference import prepare
from production_gate import sha
C=R/'caseC/input_00afe0f5'; B=R.parent/'C38.2_caseD_bg'
for f in ('production_gate.py','validate_geometry.py','audit_voxels.py','native_registration.py','v4_geometry_helpers.py','probe_case_d_memory.py'):
 shutil.copyfile(R/f,Q/f)
inv=json.loads((R/'REFERENCE_PACKAGING_INVENTORY_1130.json').read_text()); inventory={v['case']:v for v in inv['cases']}
S=H/'FluidX3D'; shutil.copytree(C/'source/core/cfd_core/FluidX3D',S,ignore=shutil.ignore_patterns('bin','temp'))
d=S/'src/defines.hpp'; old=d.read_text();assert old.count('#define LUW_CASEC_KEEP_FLAT_FILL')==1 and old.count('#define LUW_CLOSED_SOLID_VOXEL')==1; d.write_text(old.replace('#define LUW_CASEC_KEEP_FLAT_FILL\n',''))
p=S/'src/setup.cpp'; old=p.read_text(); assert old==(R/'FluidX3D/src/setup.production_candidate.cpp').read_text(); anchor='                if (std::system("python3 production_gate.py") != 0) print_error("Production geometry gate failed before first step");';assert old.count(anchor)==1
p.write_text(old.replace(anchor,anchor+'\n                if (std::system("python3 native_registration.py .") != 0) print_error("Native registration undecidable before first step");\n                if (std::getenv("LUW_PREFLIGHT_ONLY")) return;'))
with (A/'SETUP.diff').open('x') as f:f.writelines(difflib.unified_diff(old.splitlines(True),p.read_text().splitlines(True),fromfile='caseC_production_setup',tofile='batch23_setup'))
with tarfile.open(Q/'source.tar.gz','x:gz',compresslevel=3) as t:t.add(S,arcname='FluidX3D')
man={'source_sha':sha(Q/'source.tar.gz'),'source_files':{'FluidX3D/'+x.relative_to(S).as_posix():sha(x) for x in S.rglob('*') if x.is_file()},'cases':{}}
baseA_path=R.parent/'caseA_S1/s1_results.json'; baseA=json.loads(baseA_path.read_text()); uh=json.loads((baseA_path.parent/'caseA_observations_official.json').read_text())['UH']; a_sources={'A_dx2':R.parent/'caseA_r9_2m_tacc_v2/stage/caseA','A_dx4':R.parent/'caseA_fields_dx2_4_10/stage/caseA_dx4'}
bgz={'BG_1H':('BG_1H_v4_20261115_1050','BG_1H_v4_result.zip','bg_stage.tar.gz'),'BG_3H':('BG_3H_v4_20261115_1050','BG_3H_v4_result.zip','bg_stage.tar.gz'),'D':('CaseD_v3_20261115_1001','caseD_result.zip','cased_stage.tar.gz')}
for key in ('BG_1H','BG_3H','D','A_dx2','A_dx4'):
 D=H/'decks'/key;shutil.copytree(R/'decks_frozen'/key,D); cfg=prepare(key,inv,D)
 for n in ('production_gate.py','validate_geometry.py','audit_voxels.py','native_registration.py','v4_geometry_helpers.py'):shutil.copyfile(Q/n,D/n)
 baseline=[]
 if key in bgz:
  dr,zname,tname=bgz[key]; hist=B/dr/zname
  with zipfile.ZipFile(hist) as z:
   assert z.testzip() is None
   o=json.loads(z.read('pointvalues.json'))
  with tarfile.open(B/dr/tname) as t:
   for rel in inventory[key]['deck_inputs_sha256']:
    m,=[m for m in t.getmembers() if m.isfile() and m.name.endswith('/'+rel)];assert hashlib.sha256(t.extractfile(m).read()).hexdigest()==sha(D/rel),rel
  uh0=o['UH_mps']; dx=cfg['dx']; origin=(850,550) if key=='D' else cfg['dims_xyz'][:2]; sites=[c['xy'] for c in json.loads(zipfile.ZipFile(hist).read('geometry_gate.json'))['open_columns']]
  for p in o['rows']:
   x,y,z=p['c38_xyz_m'];baseline.append(dict(kind=p['kind'],point_id=str(p['id']),x_m=x,y_m=y,z_agl_m=z,old_u=p['u_mps'],old_v=p['v_mps'],old_w=p['w_mps'],old_vector_speed=uh0*p['speed_over_UH']))
 else:
  hist=baseA_path; uh0=uh;origin=(0,0);a=baseA['grids'][key[2:]];sites=[x['xy_m'] for x in a['open_ground_columns']]
  for rel in inventory[key]['deck_inputs_sha256']:assert sha(a_sources[key]/rel)==sha(D/rel),rel
  for kind,group in a['groups'].items():
   for p in group['rows']:
    x,y,z=p['coord_m'];baseline.append(dict(kind=kind,point_id=str(p['id']),x_m=x,y_m=y,z_agl_m=z,old_u=None,old_v=None,old_w=None,old_vector_speed=uh0*p['speed']))
 assert len(baseline)==len({(p['kind'],p['point_id']) for p in baseline}); (D/'points.json').write_text(json.dumps(dict(rows=baseline,xy_translation_m=origin,sites=sites,baseline_path=str(hist),UH_mps=uh0),allow_nan=False))
 arc=Q/(key+'.tar.gz');
 with tarfile.open(arc,'x:gz',compresslevel=2) as t:t.add(D,arcname=key)
 man['cases'][key]=dict(sha=sha(arc),inputs={p.relative_to(D).as_posix():sha(p) for p in D.rglob('*') if p.is_file()},core=inventory[key]['dims_xyz'],steps=inventory[key]['steps'],window=inventory[key]['avg_start_stride_steps'],points=len(baseline),baseline=str(hist),baseline_sha=sha(hist)); print(key,cfg['dims_xyz'],len(baseline),sites,flush=True)
(Q/'MANIFEST.json').write_text(json.dumps(man,indent=2)); shutil.copyfile(Q/'MANIFEST.json', A/'MANIFEST.json')
