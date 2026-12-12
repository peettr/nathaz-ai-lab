from pathlib import Path
import hashlib, json, shutil, tarfile
import numpy as np
D=Path(__file__).resolve().parent
V=D.parent/'C38.2_voxel_fix_v3_20261201_103011'
P=D/'payload'; T=D/'source_check'; S=D/'stage'; S.mkdir()
old=D.parent/'caseA_fields_voxfix_v3/condor_e2b229c7/stage_0a3da985'
def sha(p):
    with p.open('rb') as f: return hashlib.file_digest(f,'sha256').hexdigest() if hasattr(hashlib,'file_digest') else hashlib.sha256(f.read()).hexdigest()
def pack(p,base,names):
    with tarfile.open(p,'x:gz',compresslevel=3) as a:
        for n in names:a.add(base/n,arcname=n)
m=json.loads((P/'MANIFEST.json').read_text()); src=m['source_files']; rel='FluidX3D/src/closed_solid_voxel.hpp'
assert {k:sha(T/k) for k in src}==src
shutil.copyfile(V/rel,T/rel)
new={k:sha(T/k) for k in src}; assert [k for k in src if src[k]!=new[k]]==[rel]
(D/'source_delta.json').write_text(json.dumps({rel:[src[rel],new[rel]]},indent=2))
(P/'source.tar.gz').unlink(); pack(P/'source.tar.gz',T,['FluidX3D']); m.update(source_sha=sha(P/'source.tar.gz'),source_files=new)
for case in ('A_dx2','A_dx4'):
    t=T/case; cm=m['cases'][case]; assert {k:sha(t/k) for k in cm['inputs']}==cm['inputs']
    cfg=json.loads((t/'production_gate.json').read_text()); nx,ny,nz=cfg['dims_xyz']; dx=cfg['dx']; g=int(cfg['ground_index']); core=cm['core'][2]
    stl,= (t/'proj_temp').glob('*_PF.stl'); dt=np.dtype([('f','<f4',(12,)),('a','<u2')]); raw=stl.read_bytes(); assert len(raw)==84+50*int.from_bytes(raw[80:84],'little')
    v=np.frombuffer(raw,dtype=dt,offset=84)['f'][:,3:].reshape(-1,3,3).astype(np.float64); assert len(v)==24
    import sys
    sys.path.insert(0,str(V)); from section_oracle import reference
    # Independent parity on absolute x/y nodes; the oracle takes z registered +1.
    v=(v-v.min((0,1)))/dx; v[:,:,2]+=1
    r=reference(v,(nx,ny,nz)); cfg['core_sha256']=hashlib.sha256(memoryview(r[:core]).cast('B')).hexdigest()
    r[0]=True; r[:g+1,:,[0,-1]]=True; r[:g+1,[0,-1],:]=True
    np.save(t/'reference_solid.npy',r,allow_pickle=False); cfg['reference_sha256']=sha(t/'reference_solid.npy')
    (t/'production_gate.json').write_text(json.dumps(cfg,indent=2)); shutil.copyfile(D/'production_gate_v4.py',t/'production_gate.py')
    inputs={k:sha(t/k) for k in cm['inputs']}; assert {k for k in inputs if inputs[k]!=cm['inputs'][k]}=={'production_gate.py','reference_solid.npy','production_gate.json'}
    p=P/(case+'.tar.gz'); p.unlink(); pack(p,T,[case]); cm.update(sha=sha(p),inputs=inputs)
(P/'MANIFEST.json').write_text(json.dumps(m,indent=2)); pack(S/'payload_A.tar.gz',D,['payload']); print('payload SHA',sha(S/'payload_A.tar.gz'))
for n in ('export3d.py','bg_gpu_reference.py','python_env_9ede6bbb.sh','run_case_a.sh'):
    shutil.copyfile(old/n,S/n)
s=(old/'node_case_a.py').read_text().replace('ae4497036f0941e19753a266c60d5ad9e9c8bb489411c659f240a202cd33550f',sha(S/'payload_A.tar.gz')).replace("reg['status']=='PASS'", "reg['status']=='PASS' and reg['selected_offset_xy_m']==[0,0]")
s=s.replace("'production_gate.json','solver.log'", "'production_gate.json','solver.log'")
(S/'node_case_a.py').write_text(s)
