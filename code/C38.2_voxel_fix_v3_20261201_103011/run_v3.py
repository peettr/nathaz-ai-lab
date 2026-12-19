"""CPU geometry replay only; never calls the LBM solver or OpenCL runtime."""
from run_v2 import cases, write
from replay_fixed import *
from section_oracle import reference
from validate_geometry import verify_mask
from collections import defaultdict, Counter
import tempfile

TARGET={'CaseE','CaseA_dx2','CaseA_dx4','BG_1H','BG_3H','CaseD'}
V2=ROOT/'C38.2_voxel_fix_20261130_080100_v2'

def runs(plane):
    row,col=np.nonzero(np.diff(plane,axis=1,prepend=False,append=False))
    out=defaultdict(list)
    for r,a,b in zip(row[::2],col[::2],col[1::2]):out[int(r)].append((int(a),int(b)-1))
    return out

def fmt(a):return ';'.join(f'{i}:{j}' for i,j in a)

def audit_walls(name,old,v2,v3,k0,o,dx,w):
    report={}
    for axis in 'xy':
        n=ne=d=0;shapes=Counter()
        for k in range(k0,len(v3)):
            planes=[m[k] if axis=='x' else m[k].T for m in (old,v2,v3)]
            if not any(p.any() for p in planes):continue
            a,b,c=map(runs,planes)
            for j in sorted(a.keys()|b.keys()|c.keys()):
                p,q,r=a.get(j,[]),b.get(j,[]),c.get(j,[])
                n+=1;ne+=p!=r;d+=p!=q
                shapes['legacy_empty' if not p else 'v3_empty' if not r else 'different_run_count' if len(p)!=len(r) else 'same' if p==r else 'different_endpoint']+=1
                w.writerow((name,axis,k,o[2]+k*dx,j,o[1 if axis=='x' else 0]+j*dx,o[0 if axis=='x' else 1],dx,fmt(p),fmt(q),fmt(r),int(p==r)))
        report[axis]=dict(nonempty_transects=n,v2_diff=d,v3_diff=ne,**shapes)
    return report

def main():
    rows=[]; by_building=[]; summary={}
    for f in (V2/'FluidX3D/src/closed_solid_voxel.hpp',OUT/'FluidX3D/src/closed_solid_voxel.hpp',OUT/'replay_v2',OUT/'replay_voxel'):record(f)
    with gzip.open(OUT/'XY_WALL_COLUMNS.csv.gz','xt',newline='') as f:
        w=csv.writer(f);w.writerow(('case','wall_axis','k','z_m','transverse_index','transverse_m','axis_origin_m','dx_m','legacy_runs_inclusive','v2_runs_inclusive','v3_runs_inclusive','legacy_eq_v3'))
        for name,v,dims,o,dx,g in cases():
            V=transformed(v,dims,dx)
            m,topo=fixed_mask(V,dims,name)
            # Independent parity sweep accepts physical XY and registered Z; use extended precision.
            phys=V.astype(np.longdouble);phys[:,:,:2]-=1
            ref=reference(phys,dims)
            if name.startswith('CaseC'):m[:10]=ref[:10]=True
            result,layers=verify_mask(name,m,ref,o[2],dx,g);rows.extend(layers)
            k0=max(0,int(np.floor((g-o[2])/dx))+1)
            rv=(V.astype(np.longdouble)-1)*dx+np.array(o)
            pp=partition(rv,dims,o,dx,(0.,0.),g)
            no=0; no_nodes=0
            for j,P,I,h,lo,hi in pp:
                entry=0; nodes=0
                for k in range(k0,min(len(m),int(np.floor((h-o[2])/dx))+1)):
                    nodes+=int((P&ref[k]).sum());zone=I&ref[k];n=int(zone.sum())
                    if not n:continue
                    missing=int((zone&~m[k]).sum());entry+=1
                    by_building.append(dict(case=name,roof_group=j,k=k,roof_m=float(h),interior=n,missing=missing,verdict='PASS' if missing<=1 and 200*(n-missing)>=199*n else 'FAIL'))
                if not entry:
                    no+=1;no_nodes+=nodes==0
                    by_building.append(dict(case=name,roof_group=j,k='',roof_m=float(h),interior=0,missing='',verdict='NO_ERODED_INTERIOR'))
            result.update(topo,roof_groups=len(pp),no_eroded_roof_groups=no,no_sampled_roof_groups=no_nodes)
            if name in TARGET:
                with tempfile.TemporaryDirectory(prefix='voxel_v3_') as t:
                    a,b=Path(t)/'tri',Path(t)/'mask';V.astype('<f4').tofile(a)
                    subprocess.run([str(OUT/'replay_v2'),*map(str,dims),str(len(V)),str(a),str(b)],check=True,capture_output=True)
                    pre=np.fromfile(b,np.uint8).reshape(dims[::-1]).astype(bool)
                old,legacy=ray_mask(v,dims,dx);result.update(legacy)
                result.update(overlap_translation_xor=int((m[:,:-1,:-1]!=pre[:,1:,1:]).sum()),v2_low_side_solids=int(pre[:,0,:].sum()+pre[:,1:,0].sum()),v3_new_high_side_solids=int(m[:,-1,:].sum()+m[:,:-1,-1].sum()))
                k=k0
                def bbox(s):
                    y,x=np.nonzero(s);return [int(x.min()),int(x.max()),int(y.min()),int(y.max())] if x.size else []
                result.update(first_agl_k=k,first_agl_bbox_indices=[bbox(a[k]) for a in (old,pre,m)],origin=list(o),dx=dx)
                if name.startswith('CaseA'):
                    def extent(a):return np.flatnonzero(a[:,a.shape[1]//2,a.shape[2]//2]).tolist()
                    xy=(int(round((352-o[0])/dx)),int(round((352-o[1])/dx)))
                    def levels(a,x,y):return np.flatnonzero(a[:,y,x]).tolist()
                    result.update(center_roof_z_index=[max(levels(a,*xy),default=-1) for a in (old,pre,m)],slab_top_index=[max(levels(a,20,30),default=-1) for a in (old,pre,m)])
                result['wall_axes']=audit_walls(name,old,pre,m,k0,o,dx,w)
                result['gate4_pass']=all(not q['v3_diff'] and q['nonempty_transects'] for q in result['wall_axes'].values())
                del old,pre
            summary[name]=result; print(name,json.dumps(result),flush=True)
    assert TARGET <= summary.keys() and len(summary)==9
    write('GATES_1_3_LAYERS.csv',rows);write('ROOF_INTERIOR.csv',by_building)
    for fn,obj in [('SUMMARY.json',summary),('INPUT_SHA256.json',MAN)]:
        with (OUT/fn).open('x') as f:json.dump(obj,f,indent=2)
    for gate,key in enumerate(('interior_failed_layers','height_wrong_columns','exterior_or_perimeter_errors'),1):
        print('GATE',gate,'PASS' if not any(r[key] for r in summary.values()) else 'FAIL',key,flush=True)
    print('GATE 4', 'PASS' if all(summary[n]['gate4_pass'] for n in TARGET) else 'FAIL',sorted(TARGET),flush=True)
    return 0 if all(r['pass_all'] and r.get('gate4_pass',True) for r in summary.values()) else 2

if __name__=='__main__':raise SystemExit(main())
