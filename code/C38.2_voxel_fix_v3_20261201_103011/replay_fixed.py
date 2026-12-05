import csv
import subprocess
from audit_voxels import *


def transformed(v,dims,dx):
    # setup.cpp: scale around read_stl's zero center; then shift scaled min to (1,1,1).
    scale=np.float32(dims[0])/np.float32(np.ptp(v[:,:,0]))
    target_scale=np.float32(1/dx)
    if not np.isclose(scale,target_scale,rtol=2e-6):
        raise ValueError((dims,dx,float(scale),float(target_scale)))
    scaled=v*scale
    return scaled+(np.float32(1)-scaled.min((0,1)))


def fixed_mask(V,dims,name):
    with __import__('tempfile').TemporaryDirectory(dir=OUT,prefix='replay_') as d:
        a,b=Path(d)/'tri.f32',Path(d)/'mask.u8'
        V.astype('<f4').tofile(a)
        p=subprocess.run([str(OUT/'replay_voxel'),*map(str,dims),str(len(V)),str(a),str(b)],capture_output=True,text=True)
        if p.returncode: raise RuntimeError(f'{name}: {p.stderr}')
        return np.fromfile(b,np.uint8).reshape(dims[::-1]).astype(bool),json.loads(p.stdout)


def main():
    import argparse
    ap=argparse.ArgumentParser(); ap.add_argument('--output',default='verified_replay'); arg=ap.parse_args()
    result=OUT/arg.output; result.mkdir(exist_ok=False)
    rows=[]; summary={}; delta=[]
    def check(name,v,dims,o,dx,g,case_c=False,case_a=False):
        V=transformed(v,dims,dx)
        m,topo=fixed_mask(V,dims,name)
        if case_c: m[:10]=True # v7 flat-ground fill retained, separate from voxelizer
        physical=(V-1)*np.float32(dx); physical[:,:,2]+=o[2]+dx
        if case_a:
            roof=max(roofs(physical),key=lambda t:float(t[:,:,2].max()))
            part=partition(roof,dims,o,dx,(dx,dx),g)
        else:
            # Select only above-datum roofs in original STL coordinates, before
            # the transform that shifts the slab top by one cell.
            roofs_original=v[(np.ptp(v[:,:,2],axis=1)<.001)&(v[:,:,2].min(1)>.5)]
            scale=np.float32(dims[0])/np.float32(np.ptp(v[:,:,0]))
            pmin=(v*scale).min((0,1))
            transformed_roof=(roofs_original*scale+(np.float32(1)-pmin)-1)*np.float32(dx)
            transformed_roof[:,:,2]+=o[2]+dx
            part=partition(transformed_roof,dims,o,dx,(dx,dx),g)
        # partition returns a VTK roof label; table tests AGL heights, so subtract datum.
        part=[(j,P,I,h-g,a,b) for j,P,I,h,a,b in part]
        start=len(rows)
        table(name,part,dict(enumerate(m)),o,dx,g,'fixed_production_cpp_cpu_replay',rows)
        rr=rows[start:]
        # Frozen task threshold; post-process from independently rasterized STL roof polygons.
        for r in rr:
            n,s=r['interior_cells'],r['interior_solid']
            r['gate']='UNRESOLVED' if not n else 'FAIL' if n-s>1 or s/n<.995 else 'PASS'
        summary[name]=dict(dims=dims,dx=dx,groups=len(part),layers=len(rr),fail=sum(r['gate']=='FAIL' for r in rr),unresolved=sum(r['gate']=='UNRESOLVED' for r in rr),**topo)
        print(name,summary[name],flush=True)
    base=ROOT/'C38.2_caseD_bg'
    for name,d,st,ar in [('BG_1H','BG_1H_v4_20261115_1050','bg','BG_1H_v4'),('BG_3H','BG_3H_v4_20261115_1050','bg','BG_3H_v4'),('CaseD','CaseD_v3_20261115_1001','cased','caseD')]:
        p=base/d;v=stl(p/(st+'_stage.tar.gz'));dims,o,dx,_,g=archive(p/(ar+'_result.zip'))
        check(name,v,dims,o,dx,g)
    for cfg in ('0D','1D','2D'):
        v=stl(ROOT/'C38.2_caseC/run_20261128_2141_v7/payload'/f'caseC_{cfg}.tar.gz'); check('CaseC_'+cfg,v,(250,150,75),(0,0,-20),2.,0.,case_c=True)
    A=ROOT/'caseA_fields_dx2_4_10'; md=json.loads(record(A/'out_3697242/meta.json').read_text())
    for dx0 in (2,4):
        meta=md[f'dx{dx0}'];gp=ROOT/'caseA_r9_2m_tacc_v2/stage/caseA/proj_temp/CaseA_PF.stl' if dx0==2 else A/'stage/caseA_dx4/proj_temp/CaseA_PF.stl'
        check(f'CaseA_dx{dx0}',stl(gp),tuple(meta['dims_xyz']),meta['origin_xyz_m'],meta['spacing_xyz_m'][0],0.,case_a=True)
    fields=list(rows[0]);
    with (result/'FIXED_BUILDING_LAYERS.csv').open('x') as f:
        w=csv.DictWriter(f,fields);w.writeheader();w.writerows(rows)
    E=ROOT/'R21.4a_T5_caseE_WM_retry2'
    with tarfile.open(record(E/'stage_t5.tar.gz')) as t:b=t.extractfile('stage/cases/E_s102_off/proj_temp/CaseE_PF.stl').read()
    v=np.frombuffer(b[84:],dtype=np.dtype([('n','<f4',3),('v','<f4',(3,3)),('a','<u2')]))['v']
    mdata=np.load(record(E/'evidence/E_s102_off_thin.npz'));meta=json.loads(mdata['metadata'].item()); dims=tuple(meta['dims']);k0=meta['k_start']
    m,topo=fixed_mask(transformed(v,dims,1.),dims,'CaseE')
    old,_=ray_mask(v,dims,1.)
    archived=mdata['fluid']<=.5
    with gzip.open(result/'CASE_E_CHANGED_CELLS.csv.gz','xt',newline='') as f:
        w=csv.writer(f);w.writerow(['comparison','k','x','y','old_solid','new_solid'])
        for mode,o,n,k in [('replay',old,m,0),('archived_VTK_vs_new_replay',archived,m[k0:k0+len(archived)],k0)]:
            for j,(a,b) in enumerate(zip(o,n),k):
                yy,xx=np.nonzero(a!=b);delta.append(dict(comparison=mode,k=j,z_label_m=meta['origin'][2]+j,**compare(b,a)))
                w.writerows((mode,j,x,y,int(a[y,x]),int(b[y,x])) for y,x in zip(yy,xx))
    with (result/'CASE_E_LAYER_DELTA.csv').open('x') as f:
        w=csv.DictWriter(f,list(delta[0]));w.writeheader();w.writerows(delta)
    # VTK is after setup/boundary marks. Establish archived-versus-legacy mismatch separately.
    summary['CaseE']=dict(**topo,full_replay_xor=sum(r['xor'] for r in delta if r['comparison']=='replay'),archived_vs_new_xor=sum(r['xor'] for r in delta if r['comparison']!='replay'),archived_vs_old_replay_xor=int(np.count_nonzero(archived!=old[k0:k0+len(archived)])),archive_k=[k0,k0+len(archived)-1]); print(summary['CaseE'],flush=True)
    (result/'SUMMARY.json').write_text(json.dumps(summary,indent=2));(result/'INPUT_SHA256.json').write_text(json.dumps(MAN,indent=2))

if __name__=='__main__': main()
