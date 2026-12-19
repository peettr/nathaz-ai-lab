"""Geometry-only qualification and one-factor ray tests; no flow inputs."""
from audit_voxels import *
from collections import Counter

def main():
    rows=[]; tests={}; out={}
    base=ROOT/'C38.2_caseD_bg'
    for case,d,pre,zipstem in [('BG_1H','BG_1H_v4_20261115_1050','bg','BG_1H_v4'),('CaseD','CaseD_v3_20261115_1001','cased','caseD')]:
        p=base/d;v=stl(p/(pre+'_stage.tar.gz'));dims,o,dx,a,g=archive(p/(zipstem+'_result.zip')); P=partition(v,dims,o,dx,(2,2),g)
        m,_=ray_mask(v,dims,dx); j,_=ray_mask(v,dims,dx,jitter=(.013,.007)); ded,_=ray_mask(v,dims,dx,unique=True)
        tests[case]={}
        for n,mask in [('frozen',m),('jitter_only',j),('unique_depth_only',ded)]:
            c=[]
            for _,full,I,_,_,_ in P:
                c.append(int(np.sum(mask[12]&I)))
            z=[int(I.sum()) for _,_,I,*_ in P]
            tests[case][n]=dict(empty_interiors=sum(x==0 for x in c),complete_interiors=sum(x==y for x,y in zip(c,z)),interior_fluid=sum(z)-sum(c),plane12_xor=int((mask[12]!=a[12]).sum()))
        # Exact triangle repeats ignoring ordering/winding.
        repeats=Counter(tuple(sorted(tuple(x) for x in t)) for t in v)
        tests[case]['duplicate_triangle_groups']=dict(Counter(str(x) for x in repeats.values() if x>1))
    p=ROOT/'C38.2_caseC/run_20261128_2141_v7';out['caseC']={}
    for cfg in ('0D','1D','2D'):
        v=stl(p/'payload'/f'caseC_{cfg}.tar.gz');dims=(250,150,75);o=(0,0,-20);m,_=ray_mask(v,dims,2);P=partition(v,dims,o,2,(2,2),0)
        out['caseC'][cfg]=[]
        for idx,mask,I,h,lo,hi in P:
            hits=m[11:,mask]; first=np.where(hits.any(0),hits.argmax(0)+11,-1)
            out['caseC'][cfg].append(dict(building=idx,center_xy_m=((lo[:2]+hi[:2])/2).tolist(),roof_m=h,first_solid_k_hist={int(k):int(n) for k,n in zip(*np.unique(first,return_counts=True))},solid_in_footprint_k11_k12_k13=hits[:3].sum(1).tolist()))
    meta_root=ROOT/'caseA_fields_dx2_4_10'; post=meta_root/'out_3697242'; new=ROOT/'caseA_dx10_v2'; newpost=new/'post/out_3710432'; old2=ROOT/'caseA_r9_2m_tacc_v2/stage/caseA/proj_temp/CaseA_PF.stl'
    for key,folder,meta,mesh in [('dx2',post,json.loads(record(post/'meta.json').read_text())['dx2'],old2),('dx4',post,json.loads(record(post/'meta.json').read_text())['dx4'],meta_root/'stage/caseA_dx4/proj_temp/CaseA_PF.stl'),('dx10_original',post,json.loads(record(post/'meta.json').read_text())['dx10'],meta_root/'stage/caseA_dx10/proj_temp/CaseA_PF.stl'),('dx10_v2',newpost,json.loads(record(newpost/'meta.json').read_text()),new/'CaseA_PF.stl')]:
        dim=tuple(meta['dims_xyz']);o=meta['origin_xyz_m'];dx=meta['spacing_xyz_m'][0];v=stl(mesh)
        file=record(folder/(f'{key.split("_")[0]}_fluid.npy.gz'));assert MAN[str(file)]==(meta.get('quantities') or meta['fields'])['fluid']['sha256']
        with gzip.open(file,'rb') as f:s=np.load(f,allow_pickle=False)<=.5
        assert s.shape==tuple(reversed(dim));top=roofs(v)[-1] if len(roofs(v))==1 else max(roofs(v),key=lambda g:g[0,0,2]);assert np.allclose(top.min((0,1))[:2],[336,336]) and np.allclose(top.max((0,1))[:2],[368,368])
        V=(top-v.min((0,1)))*np.float32(dim[0]/np.ptp(v[:,:,0]))*np.float32(dx)
        V[:,:,2]+=o[2]+dx; ground_label=-4.8571425 if key=='dx10_v2' else 0.
        Q=partition(V,dim,o,dx,(dx,dx),ground_label)
        for k,layer in enumerate(s):
            label=o[2]+k*dx
            if not ground_label<label<float(V[:,:,2].max())+dx:continue
            _,full,i,*_=Q[0];row=dict(case=key,k=k,z_label_m=label,expected_footprint_cells=int(full.sum()),solid_in_footprint=int((full&layer).sum()),interior_cells=int(i.sum()),interior_fluid=int((i&~layer).sum()),roof_transition=bool(label>=float(V[:,:,2].max())-dx));rows.append(row)
        ar=[r for r in rows if r['case']==key and not r['roof_transition']];out[key]={'source':str(file),'central_layers':len(ar),'footprint_cells':ar[0]['expected_footprint_cells'],'minimum_solid':min(r['solid_in_footprint'] for r in ar),'max_interior_fluid':max(r['interior_fluid'] for r in ar),'max_interior_cells':max(r['interior_cells'] for r in ar)}
    # Engineering screening tier, not a claim of exact geometry: one isolated cell per
    # footprint per layer at most and >=99.5% solid; retain strict >=99.9% in audit table.
    vals=list(csv.DictReader((OUT/'building_layers.csv').open()))
    for case in ('BG_1H','BG_3H','CaseD','CaseE'):
        r=[a for a in vals if a['case']==case and a['source']=='archived_VTK_fluid']; fails=[]; no=[]
        for x in r:
            n=int(x['interior_cells']);s=int(x['interior_solid']);
            if not n:no.append(x);continue
            if n-s>1 or s/n<.995:fails.append(x)
        out[case]=dict(geometry_screen='FAIL' if fails else ('UNRESOLVED' if no else 'PASS_CHECKED_INTERIORS'),rows=len(r),failed_rows=len(fails),failed_groups=len({x['building'] for x in fails}),unresolved_rows=len(no),min_rate=min(float(x['interior_rate']) for x in r if x['interior_rate']))
    for name,obj in [('mechanism_controls.json',tests),('qualification.json',out),('input_sha256_supplement.json',MAN)]:
        with (OUT/name).open('x') as f:json.dump(obj,f,indent=2)
    with (OUT/'caseA_single_building.csv').open('x') as f:w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
    print(json.dumps({k:v for k,v in out.items() if k!='caseC'}));print(json.dumps(tests))

def screen_replay(path):
    # Commissioned threshold, frozen before repairs: fail if either condition holds.
    from collections import defaultdict
    groups=defaultdict(list)
    with open(path,newline='') as f:
        for r in csv.DictReader(f): groups[r['case']].append(r)
    expected={'BG_1H':9,'BG_3H':9,'CaseD':83,'CaseC_0D':8,'CaseC_1D':9,'CaseC_2D':9,'CaseA_dx2':1,'CaseA_dx4':1}
    if set(groups)!=set(expected): raise ValueError('missing replay cases')
    result={}
    for k,rows in groups.items():
        keys={(r['building'],r['k']) for r in rows}; buildings={r['building'] for r in rows}
        if len(keys)!=len(rows) or len(buildings)!=expected[k]: raise ValueError(f'{k}: duplicate rows or missing buildings')
        counts=[(int(r['interior_cells']),int(r['interior_solid'])) for r in rows]
        if any(not 0<=s<=n for n,s in counts): raise ValueError(f'{k}: invalid interior counts')
        bad=sum(n>0 and (n-s>1 or 200*s<199*n) for n,s in counts)
        unresolved=sum(n==0 for n,s in counts)
        result[k]=dict(buildings=len(buildings),rows=len(rows),failed_rows=bad,unresolved_rows=unresolved,
            missed=sum(n-s for n,s in counts),result='FAIL' if bad else 'UNRESOLVED' if unresolved else 'PASS')
    print(json.dumps(result,indent=2)); return 0 if all(r['result']=='PASS' for r in result.values()) else 2

def verify_mask(name,actual,ref,z0,dx,ground):
    if actual.shape!=ref.shape or actual.ndim!=3:raise ValueError('bad mask shapes')
    def top(a):
        t=np.full(a.shape[1:],-1,dtype=int)
        for k,m in enumerate(a):t[m]=k
        return t
    h,r=top(actual),top(ref)
    height=int(np.count_nonzero(h!=r));rows=[];bad=0;edge=0
    for k,(a,b) in enumerate(zip(actual,ref)):
        i=nd.binary_erosion(b,np.ones((3,3))); n=int(i.sum());missing=int(np.count_nonzero(i&~a));extra=int(np.count_nonzero(a&~b));perim=int(np.count_nonzero(b&~i&~a));
        failed=n>0 and (missing>1 or 200*(n-missing)<199*n)
        bad+=int(failed);edge+=extra+perim
        rows.append(dict(case=name,k=k,z=z0+dx*k,expected=int(b.sum()),actual=int(a.sum()),interior=n,interior_missing=missing,interior_fail=bool(failed),exterior_extra=extra,perimeter_missing=perim))
    return dict(interior_failed_layers=bad,height_wrong_columns=height,above_roof=int(np.count_nonzero(h>r)),below_roof=int(np.count_nonzero(h<r)),exterior_or_perimeter_errors=edge,pass_all=(bad==height==edge==0)),rows

if __name__=='__main__':
    import sys
    if len(sys.argv)==2: raise SystemExit(screen_replay(sys.argv[1]))
    main()
