from replay_fixed import *
from section_oracle import reference
from validate_geometry import verify_mask
V1=ROOT/'C38.2_voxel_fix_20261130_064440'
def write(name,rows):
    with (OUT/name).open('x') as f:
        w=csv.DictWriter(f,list(rows[0]));w.writeheader();w.writerows(rows)

def cases():
    for name,d,st,ar in [('BG_1H','BG_1H_v4_20261115_1050','bg','BG_1H_v4'),('BG_3H','BG_3H_v4_20261115_1050','bg','BG_3H_v4'),('CaseD','CaseD_v3_20261115_1001','cased','caseD')]:
        p=ROOT/'C38.2_caseD_bg'/d;dims,o,dx,_,g=archive(p/(ar+'_result.zip'));yield name,stl(p/(st+'_stage.tar.gz')),dims,o,dx,g
    for cfg in ('0D','1D','2D'):
        yield 'CaseC_'+cfg,stl(ROOT/'C38.2_caseC/run_20261128_2141_v7/payload'/f'caseC_{cfg}.tar.gz'),(250,150,75),(0,0,-20),2.,0.
    A=ROOT/'caseA_fields_dx2_4_10';md=json.loads(record(A/'out_3697242/meta.json').read_text())
    for dx in (2,4):
        m=md[f'dx{dx}']; gp=ROOT/'caseA_r9_2m_tacc_v2/stage/caseA/proj_temp/CaseA_PF.stl' if dx==2 else A/'stage/caseA_dx4/proj_temp/CaseA_PF.stl'
        yield f'CaseA_dx{dx}',stl(gp),tuple(m['dims_xyz']),m['origin_xyz_m'],m['spacing_xyz_m'][0],0.
    E=ROOT/'R21.4a_T5_caseE_WM_retry2'
    with tarfile.open(record(E/'stage_t5.tar.gz')) as t:b=t.extractfile('stage/cases/E_s102_off/proj_temp/CaseE_PF.stl').read()
    v=np.frombuffer(b[84:],dtype=np.dtype([('n','<f4',3),('v','<f4',(3,3)),('a','<u2')]))['v']
    m=np.load(record(E/'evidence/E_s102_off_thin.npz'));md=json.loads(m['metadata'].item());yield 'CaseE',v,tuple(md['dims']),md['origin'],1.,0.

def main():
    rows=[]; buildings=[]; summaries={}
    for name,v,dims,o,dx,g in cases():
        V=transformed(v,dims,dx);m,topo=fixed_mask(V,dims,name);ref=reference(V,dims)
        if name.startswith('CaseC'):m[:10]=ref[:10]=True
        # Report every roof group using STL geometry, not segmentation of the repaired mask.
        rv=V.copy(); rv[:,:,2]-=1;rv*=np.float32(dx);rv[:,:,2]+=o[2]
        rv=rv[(np.ptp(rv[:,:,2],axis=1)<.001)&(rv[:,:,2].min(1)>g+.5)]
        # Same lateral registration already present in V. Building projections use half-open ownership.
        p=partition(rv,dims,o,dx,(o[0],o[1]),g)
        result,layers=verify_mask(name,m,ref,o[2],dx,g)
        rr=[]
        for j,P,I,h,lo,hi in p:
            for k in range(max(0,int(np.floor((g-o[2])/dx))+1),min(len(m),int(np.floor((h-o[2])/dx))+1)):
                zone=I&ref[k];n=int(zone.sum());missing=int(np.count_nonzero(zone&~m[k]));
                if n: rr.append(dict(case=name,building=j,k=k,roof_label=float(h),interior=n,missing=missing,pass_internal=missing<=1 and 200*(n-missing)>=199*n))
        buildings.extend(rr); rows.extend(layers);result.update(topo,roof_groups=len(p),building_rows=len(rr),roof_groups_without_interior=len(p)-len({x['building'] for x in rr})); summaries[name]=result
        print(name,json.dumps(result),flush=True)
        if name=='CaseE':
            old,_=ray_mask(v,dims,dx)
            with __import__('tempfile').TemporaryDirectory(dir=OUT) as td:
                a,b=Path(td)/'tri',Path(td)/'mask';V.astype('<f4').tofile(a);subprocess.run([str(V1/'replay_voxel'),*map(str,dims),str(len(V)),str(a),str(b)],check=True); original=np.fromfile(b,np.uint8).reshape(dims[::-1]).astype(bool)
            with np.load(ROOT/'R21.4a_T5_caseE_WM_retry2/evidence/E_s102_off_thin.npz') as d: archive_mask=d['fluid']<=.5;start=json.loads(d['metadata'].item())['k_start']
            delta=[]
            for tag,a,b,start in [('v2_vs_v1',m,original,0),('v2_vs_old_replay',m,old,0),('old_replay_vs_archive',old[start:start+len(archive_mask)],archive_mask,start),('v2_vs_archive',m[start:start+len(archive_mask)],archive_mask,start)]:
                for j,(n,q) in enumerate(zip(a,b),start):delta.append(dict(comparison=tag,k=j,z=o[2]+j,**compare(n,q)))
            write('CASE_E_LAYER_DELTA_V2.csv',delta)
    write('THREE_GATE_LAYERS.csv',rows);write('BUILDING_INTERIORS_V2.csv',buildings);(OUT/'THREE_GATE_SUMMARY.json').write_text(json.dumps(summaries,indent=2));(OUT/'INPUT_SHA256_V2.json').write_text(json.dumps(MAN,indent=2));return 0 if all(v['pass_all'] for v in summaries.values()) else 2
if __name__=='__main__':raise SystemExit(main())
