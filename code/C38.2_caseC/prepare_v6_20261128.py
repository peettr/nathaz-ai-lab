#!/usr/bin/env python3
"""Prepare a fresh, isolated Case C v6 controller/worker from the frozen v5 input."""
from pathlib import Path
import shutil, re, hashlib, json, datetime
OLD=Path('./luw_tmp/run_20261128_1343_v5')
BASE=Path('./24_Urban_Wind_LBM/06_Logs/C38.2_caseC')
STAMP=datetime.datetime.now().strftime('%Y%m%d_%H%M')
NEW=BASE/f'run_{STAMP}_v6'
RUNTIME=Path.home()/'luw_tmp'/NEW.name
assert not NEW.exists() and not RUNTIME.exists()
NEW.mkdir();RUNTIME.mkdir()
for n in ['controller_caseC.py','remote_caseC.py','extract_caseC.py','v4_alignment.py','patch_scalar_mean.py','launch_caseC.py','check_caseC.py','probe_gpu.py']:
    shutil.copy2(OLD/n,RUNTIME/n)
shutil.copytree(OLD/'payload',RUNTIME/'payload')
# Native flags diagnosis is from a 1-step mean VTK, not an STL extrapolation.
p=RUNTIME/'extract_caseC.py';s=p.read_text()
anchor='def gate(field, case):\n'
diag='''def diagnose_ground(field):
    nx,ny,nz=field.dims
    assert nz>13
    planes=[];masks=[]
    for k in range(13):
        layer=bytearray(nx*ny)
        for j in range(ny):
            for i in range(nx):
                layer[j*nx+i]=field.value('fluid',i,j,k)>.5
        masks.append(layer)
        planes.append({'k':k,'z_label_m':field.origin[2]+k*field.spacing[2],
                       'fluid_count':sum(layer),'solid_count':len(layer)-sum(layer),
                       'edge_fluid_count':sum(layer[j*nx+i] for j in range(ny) for i in (0,nx-1))+
                           sum(layer[j*nx+i] for i in range(1,nx-1) for j in (0,ny-1))})
    layer=masks[1]; visited=bytearray(nx*ny); components=[]
    for start in range(nx*ny):
        if not layer[start] or visited[start]:continue
        queue=[start];visited[start]=1;size=0;touch_edge=False;touch_above=0;touch_below=0
        while queue:
            idx=queue.pop();j,i=divmod(idx,nx);size+=1
            touch_edge |= (i==0 or i==nx-1 or j==0 or j==ny-1)
            touch_above+=int(masks[2][idx]);touch_below+=int(masks[0][idx])
            for v in (idx-1 if i>0 else -1,idx+1 if i<nx-1 else -1,
                      idx-nx if j>0 else -1,idx+nx if j<ny-1 else -1):
                if v>=0 and layer[v] and not visited[v]:visited[v]=1;queue.append(v)
        components.append({'size':size,'touches_x_y_edge':touch_edge,
                           'upward_fluid_faces_k2':touch_above,'downward_fluid_faces_k0':touch_below})
    edge_u=[]
    for j in range(ny):
        for i in (0,nx-1):
            if layer[j*nx+i]:edge_u.append({'ij':[i,j],'uvw_mps':field.value('u_avg',i,j,1)})
    for i in range(1,nx-1):
        for j in (0,ny-1):
            if layer[j*nx+i]:edge_u.append({'ij':[i,j],'uvw_mps':field.value('u_avg',i,j,1)})
    return {'source_vtk_sha256':sha(field.path),'dimensions':field.dims,'origin':field.origin,
            'spacing':field.spacing,'layers':planes,'k1_components':components,
            'k1_edge_velocities':edge_u,
            'scope':'native 1-step post-BC mean field; adjacency in k=0..2 only'}

'''
assert s.count(anchor)==1;s=s.replace(anchor,diag+anchor)
p.write_text(s)
# Fill below physical ground from the mapped ground plane irrespective of DEM presence.
# Prior DEM-only branch leaves interior sub-ground holes in otherwise flat-base cases.
p=RUNTIME/'remote_caseC.py';s=p.read_text().replace('from extract_caseC import Field, gate, register, extract, sha','from extract_caseC import Field, gate, register, extract, sha, diagnose_ground')
a='''    run_cmd(['make','Linux','-j2'],source/'core/cfd_core/FluidX3D','build.log')
    binary=source/'core/cfd_core/FluidX3D/bin/FluidX3D';assert binary.is_file()
    for label in CASES:
'''
b='''    run_cmd(['make','Linux','-j2'],source/'core/cfd_core/FluidX3D','build.log')
    binary=source/'core/cfd_core/FluidX3D/bin/FluidX3D';assert binary.is_file()
    # Frozen baseline: obtain actual layer-by-layer mask and boundary velocities
    # before any source change, even if later patched runs fail.
    baseline=R/'0D_baseline_gate'
    shutil.copytree(R/'cases/caseC_0D',baseline,ignore=shutil.ignore_patterns('RESULTS'))
    (baseline/'conf.luwpf').write_text(modified_deck(baseline/'conf.luwpf',1,1,1))
    old_vtk=solve(binary,baseline,'0D_baseline_gate',deadline)
    old_field=Field(old_vtk)
    try:old_diag=diagnose_ground(old_field)
    finally:old_field.close()
    (E/'0D_baseline_ground_diagnostic.json').write_text(json.dumps(old_diag,indent=2))
    log('BASELINE_GROUND_DIAGNOSTIC',summary=old_diag['layers'])
    # The identical operation exists for DEM terrain. Apply it to a flat base
    # too, before velocity initialization and before boundary assignment.
    orig=setup.read_text();old='''+repr('''            if (use_profile_dem_ground) {
                std::atomic<ulong> terrain_clipped_to_solid{ 0ul };''')+''';new='''+repr('''            {
                std::atomic<ulong> terrain_clipped_to_solid{ 0ul };''')+'''
    assert orig.count(old)==1
    setup.write_text(orig.replace(old,new))
    (E/'flat_ground_fill_patch.json').write_text(json.dumps({'before':hashlib.sha256(orig.encode()).hexdigest(),
        'after':sha(setup),'old':old,'new':new},indent=2))
    run_cmd(['make','Linux','-j2'],source/'core/cfd_core/FluidX3D','build_patched.log')
    for label in CASES:
'''
assert s.count(a)==1;s=s.replace(a,b)
a='''                field=Field(vtk)
                try:
                    geometry=gate(field,label)
                    registration=register(field,case/'proj_temp'/f'caseC_{label}_PF.stl',label)
                finally:field.close()
'''
b='''                field=Field(vtk)
                try:
                    diag=diagnose_ground(field)
                    (E/f'{label}_ground_diagnostic.json').write_text(json.dumps(diag,indent=2))
                    geometry=gate(field,label)
                    registration=register(field,case/'proj_temp'/f'caseC_{label}_PF.stl',label)
                finally:field.close()
'''
assert s.count(a)==1;s=s.replace(a,b)
s=s.replace("E/f'{label}_calibration.json',R/f'{label}_solver.log',R/'build.log'", "E/f'{label}_calibration.json',E/f'{label}_ground_diagnostic.json',E/'0D_baseline_ground_diagnostic.json',E/'flat_ground_fill_patch.json',R/f'{label}_solver.log',R/'build.log',R/'build_patched.log'")
p.write_text(s)
# Controller: fresh identity, fresh private configs, v6 budget, collect native diagnostic
p=RUNTIME/'controller_caseC.py';s=p.read_text().replace('run_20261128_1343_v5_runtime',NEW.name+'_runtime').replace('c38-casec-v5-','c38-casec-v6-').replace('3.72/rate','3.05/rate')
s=s.replace("('run.log','remote_run.log'),('run.failed','remote_failed.txt'),('build.log','remote_build.log')", "('run.log','remote_run.log'),('run.failed','remote_failed.txt'),('build.log','remote_build.log'),('build_patched.log','remote_build_patched.log'),('evidence/0D_baseline_ground_diagnostic.json','0D_baseline_ground_diagnostic.json'),('evidence/0D_ground_diagnostic.json','0D_ground_diagnostic.json'),('evidence/flat_ground_fill_patch.json','flat_ground_fill_patch.json')")
s=s.replace("['colab-orphans']", "[str(pathlib.Path.home()/'bin/colab-orphans')]")
s=s.replace("'--expect-hours','1','--max-hours','1'", "'--expect-hours','1','--max-hours','1'")
p.write_text(s)
# Runtime clone and local project evidence are distinct; results must be copied
# to project root after terminal, never alter the v5 owner or v5 results.
manifest={str(p.relative_to(RUNTIME)):hashlib.sha256(p.read_bytes()).hexdigest() for p in RUNTIME.iterdir() if p.is_file()}
(NEW/'V6_PRESTART.json').write_text(json.dumps({'runtime':str(RUNTIME),'previous':str(OLD),
   'method':'native baseline mask diagnosis then unconditional existing below-ground solid fill, then native gate and 3 cases',
   'runtime_file_sha256':manifest,'input_payload_sha256':hashlib.sha256((RUNTIME/'payload/STAGING.json').read_bytes()).hexdigest()},indent=2))
print(NEW,RUNTIME)
