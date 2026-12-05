"""Validate delivered gzip arrays and compare a matched physical Case A ROI/S1."""
import csv,gzip,hashlib,io,json,math,sys,zipfile
from pathlib import Path
import numpy as np
D=Path(__file__).resolve().parent
OLD=D.parent/'caseA_fields_voxfix_v3/production_815486.0'
G4=D.parent/'caseA_fields_voxfix_v3/condor_e2b229c7/stage_0a3da985'
KEYS=('u','v','w','k','fluid')
def sha(p):
    h=hashlib.sha256()
    with p.open('rb') as f:
        for b in iter(lambda:f.read(4<<20),b''):h.update(b)
    return h.hexdigest()
def stream(p,shape):
    with gzip.open(p,'rb') as f:
        assert np.lib.format.read_magic(f)==(1,0)
        s,fort,d=np.lib.format.read_array_header_1_0(f); assert s==shape and not fort and d.str=='<f4'
        n=math.prod(s[1:])*4
        for _ in range(s[0]):
            b=f.read(n); assert len(b)==n
            a=np.frombuffer(b,dtype=d).reshape(s[1:]); assert np.isfinite(a).all(); yield a
        assert not f.read(1)
def table(f):
    rows=list(csv.DictReader(f)); d={(x['kind'],x['point_id']):x for x in rows}; assert len(rows)==len(d)==186; return d
def points(prod,c,dx):
    g=G4/(c+'_result.zip'); expect=next(line.split()[0] for line in (G4/'STAGED_SHA256').read_text().splitlines() if line.split()[-1]==g.name); assert sha(g)==expect
    with zipfile.ZipFile(g) as z:
        assert z.testzip() is None
        with z.open(c+'_pointvalues.csv') as f: prior=table(io.TextIOWrapper(f))
    with (prod/c/(c+'_pointvalues.csv')).open(newline='') as f: new=table(f)
    assert new.keys()==prior.keys(); rows=[]
    vars=('u_mean_mps','v_mean_mps','w_mean_mps','scalar_speed_mean_mps','vector_speed_mps')
    for key,a in new.items():
        b=prior[key]
        for field in ('x_m','y_m','z_agl_m','sample_x_m','sample_y_m','sample_z_m','actual_agl_m'):
            shift=dx if field in ('sample_x_m','sample_y_m') else 0
            assert abs(float(b[field])-float(a[field])-shift)<1e-9,(key,field,a[field],b[field])
        v=[float(a[k]) for k in vars[:-1]]; q=[float(b[k]) for k in vars[:-1]]; v.append(math.hypot(*v[:3])); q.append(math.hypot(*q[:3])); assert all(map(math.isfinite,v+q))
        row=dict(a)
        for k,x,y in zip(vars,v,q):row.update({k:x,'G4_'+k:y,'abs_diff_'+k:abs(x-y)})
        rows.append(row)
    with (prod/(c+'_S1_vs_C38.2_v3.csv')).open('x',newline='') as f:
        w=csv.DictWriter(f,list(rows[0]));w.writeheader();w.writerows(rows)
    return dict(reference=str(g),sha256=expect,rows=len(rows),max_abs_diff={k:max(r['abs_diff_'+k] for r in rows) for k in vars})
def main(prod):
    oldm=json.loads((OLD/'sha256_members.json').read_text()); received=json.loads((prod/'sha256_members.json').read_text()); report={}
    for dx in (2,4):
        c=f'A_dx{dx}'; p=prod/c; m=json.loads((p/'field_manifest.json').read_text()); om=json.loads((OLD/c/'field_manifest.json').read_text()); g=json.loads((p/'production_geometry_gate.json').read_text()); reg=json.loads((p/'production_registration.json').read_text()); assert g['pass_all'] and reg['selected_offset_xy_m']==[0,0]
        assert all(m[k]==om[k] for k in ('shape_zyx','origin_xyz_m','spacing_xyz_m','window','dtype','axis_order'))
        shape=tuple(m['shape_zyx']); origin=m['origin_xyz_m']; az,ay,ax=(o+(np.arange(n)-.5)*dx for o,n in zip(origin[::-1],shape)); sel=lambda a:np.flatnonzero((a>=304)&(a<=400)); sx=sel(ax); sy=sel(ay); zs=set(np.flatnonzero((az>=0)&(az<=128))); assert max(sx)+1<shape[2] and max(sy)+1<shape[1]
        flag=p/'production_flags.u8'; assert sha(flag)==g['native_sha256']==reg['native_sha256']; native=np.memmap(flag,dtype='u1',mode='r',shape=tuple(reversed(g['allocated_dims_xyz'])))
        r=dict(geometry=g,registration=reg,window=m['window'],core_dims_xyz=shape[::-1],core_center_real_m=[(float(a[0]),float(a[-1])) for a in (ax,ay,az)],core_outer_real_m=[(float(a[0]-dx/2),float(a[-1]+dx/2)) for a in (ax,ay,az)],roi=dict(x_m=[304,400],y_m=[304,400],z_m=[0,128],included='all cells including solids',old_shift_cells_xy=[-1,-1]),files={},metrics={})
        xy=np.ix_(sy,sx); xyold=np.ix_(sy+1,sx+1)
        for field in KEYS:
            name=f'dx{dx}_{field}.npy.gz'; target=prod/name; digest=sha(target); assert digest==received[name]==m['files'][name]['sha256'] and target.stat().st_size==m['files'][name]['bytes']; assert sha(OLD/name)==oldm[name]
            r['files'][field]=dict(path=str(target),sha256=digest,bytes=target.stat().st_size)
            n=0; ad=sd=mx=0.
            for k,(a,b) in enumerate(zip(stream(target,shape),stream(OLD/name,shape),strict=True)):
                if field=='fluid':assert np.array_equal(a,(native[k]&1)==0)
                if k in zs:
                    diff=np.abs(a[xy].astype('f8')-b[xyold]); n+=diff.size; ad+=diff.sum(); sd+=np.sum(diff*diff); mx=max(mx,float(diff.max()))
            assert n==len(sx)*len(sy)*len(zs)>0
            r['metrics'][field]=dict(count=n,max_abs=mx,mean_abs=ad/n,rms=math.sqrt(sd/n))
        r['s1']=points(prod,c,dx); report[c]=r
    with (prod/'VERIFIED_DELIVERY.json').open('x') as f:json.dump(report,f,indent=2,allow_nan=False)
if __name__=='__main__':main(Path(sys.argv[1]).resolve())