import csv, gzip, hashlib, io, json, math, re, zipfile
from pathlib import Path
import numpy as np

base = Path(__file__).resolve().parents[1]
root = base / 'production_815486.0'
g4 = base.parent / 'voxfix_rerun_20261130_0837/batch23_f73ef7e0/v6/A/batchA_attempt_01_G4'

def digest(p):
    h = hashlib.sha256()
    with p.open('rb') as f:
        for b in iter(lambda: f.read(4<<20), b''): h.update(b)
    return h.hexdigest()

def get(p): return json.loads(p.read_text())
def rows(s): return list(csv.DictReader(io.StringIO(s)))
def byid(rs):
    d = {(r['kind'], r['point_id']):r for r in rs}
    assert len(rs) == len(d) == 186
    return d

memb = get(root/'sha256_members.json')
assert all(digest(root/n) == h for n,h in memb.items())
status = get(root/'case_status.json')
assert status['ok'] and status['stage']=='complete' and not status['fixture']
summary = {'job':'815486.0','gpu_hours':664/3600,'core_hours':1328/3600,'cases':{}}
point_tables = {}
for dx,steps,first,stride in [(2,32000,10001,40),(4,16000,5001,20)]:
    c=f'A_dx{dx}'; d=root/c
    m=get(d/'field_manifest.json'); ext=get(d/'extraction.json'); cfg=get(d/'production_gate.json')
    reg=get(d/'production_registration.json'); gate=get(d/'production_geometry_gate.json')
    assert c==m['case']==ext['case'] and gate['pass_all'] and reg['status']=='PASS'
    win=m['window']; log=(d/'solver.log').read_text()
    assert status['cases'][c]['terminal_step']==steps and status['cases'][c]['solver_rc']==0
    assert re.findall(r'Avg samples\s*\|\s*(\d+)',log)==['550'] and 'Task finished' in log
    assert re.findall(r'Time Steps\s*\|\s*(\d+)',log)==[str(steps)] and f'_avg-{steps:09d}.vtk saved' in log
    assert win == dict(total_steps=steps,window_start_inclusive=first,window_end_inclusive=steps,stride=stride,samples=550,sampled_first=first,sampled_last=first+549*stride)
    assert ext['vtk_sha256']==m['vtk_sha256'] and ext['offset']==m['s1_offset_m']==reg['selected_offset_xy_m']
    native=d/'production_flags.u8'; assert digest(native)==gate['native_sha256']==reg['native_sha256']
    mask=np.memmap(native,mode='r',dtype='u1',shape=tuple(cfg['dims_xyz'][::-1])); solid=lambda k,j,i: bool(mask[k,j,i]&1)
    z0=m['origin_xyz_m'][2]; geom=m['geometry']; shape=tuple(m['shape_zyx'])
    for (x,y),k in zip(ext['open_ground_sites'],ext['first_fluid_k']):
        i,j=round(x/dx),round(y/dx)
        assert geom['ground']['solid_index']==k-1 and geom['ground']['first_fluid_index']==k
        assert solid(k-1,j,i) and not solid(k,j,i)
    i=j=round((352+dx)/dx); kz=round((32+dx-z0)/dx)
    for name,g in geom.items():
        axis=0 if name.startswith('x') else 1 if name.startswith('y') else 2
        s,f=g['solid_index'],g['first_fluid_index']; o=m['origin_xyz_m'][axis]
        assert abs(s-f)==1 and g['label_m']==o+(s+f)*dx/2 and g['real_m']==g['label_m']-dx/2 and g['first_fluid_label_m']==o+f*dx
        if name=='roof': assert all(solid(s,j+b,i+a) and not solid(f,j+b,i+a) for a in (-1,0,1) for b in (-1,0,1))
        if axis==0: assert all(solid(kz,j+b,s) and not solid(kz,j+b,f) for b in (-1,0,1))
        if axis==1: assert all(solid(kz,s,i+a) and not solid(kz,f,i+a) for a in (-1,0,1))
    p=d/f'{c}_pointvalues.csv'; assert digest(p)==ext['csv_sha256']
    new=byid(rows(p.read_text())); corners=byid(ext['corners'])
    archive=g4/f'{c}_result.zip'; gsha=digest(archive)
    assert gsha==archive.with_suffix('.zip.sha256').read_text().split()[0]
    with zipfile.ZipFile(archive) as z:
        assert z.testzip() is None
        reference_csv=z.read(p.name); ref_status=json.loads(z.read('case_status.json'))
        assert ref_status['ok'] and ref_status['solver_rc']==0 and ref_status['points']==186
        assert ref_status['csv_sha256']==hashlib.sha256(reference_csv).hexdigest()
        old=byid(rows(reference_csv.decode()))
        ref_flags=z.read('production_flags.u8')
        assert len(ref_flags)==native.stat().st_size
        native_same=hashlib.sha256(ref_flags).hexdigest()==gate['native_sha256']
    assert new.keys()==old.keys()==corners.keys()
    assert all(x['clamped']=='False' and x['mixed_solid']=='False' and float(x['solid_weight'])==0 for x in new.values())
    manifest={}; columns=['u_mean_mps','v_mean_mps','w_mean_mps','scalar_speed_mean_mps']
    for q in ('u','v','w','k','fluid'):
        n=f'dx{dx}_{q}.npy.gz'; f=root/n; item=m['files'][n]
        assert f.stat().st_size==item['bytes']<10**9 and item['sha256']==memb[n]
        with gzip.open(f,'rb') as fin:
            assert np.lib.format.read_magic(fin)==(1,0)
            sh,fort,dt=np.lib.format.read_array_header_1_0(fin)
            assert sh==shape and not fort and dt.str=='<f4'
            a=np.empty(sh,dtype=dt)
            av=memoryview(a).cast('B')
            chunk=4<<20
            for at in range(0,len(av),chunk):
                dest=av[at:at+chunk]
                assert fin.readinto(dest)==len(dest)
            del dest
            assert fin.read(1)==b''
        print(f'Gzip readback {n}',flush=True)
        fluid_mismatch=0
        for k in range(0,shape[0],8):
            slab=a[k:k+8]; assert np.isfinite(slab).all()
            if q=='fluid':
                assert ((slab==0)|(slab==1)).all()
                fluid_mismatch += int(np.count_nonzero((slab==0)!=((mask[k:k+8]&1)!=0)))
        if q in 'uvw':
            col=columns['uvw'.index(q)]
            for key,r in new.items():
                val=0.
                for b in corners[key]['corners']:
                    i,j,k=b['ijk']; assert bool(b['solid'])==solid(k,j,i)
                    val+=b['weight']*float(a[k,j,i])
                assert math.isclose(val,float(r[col]),abs_tol=1e-12,rel_tol=0), (key,col,val,r[col])
        manifest[n]=dict(item)
        if q=='fluid': manifest[n]['native_solid_mismatch_cells']=fluid_mismatch
        del slab,av,a
    coords=('x_m','y_m','z_agl_m','sample_x_m','sample_y_m','sample_z_m','actual_agl_m')
    delta=[]; metrics=columns+['vector_speed_mps']
    for key,r in new.items():
        o=old[key]
        assert all(float(r[k])==float(o[k]) for k in coords)
        nv=[float(r[k]) for k in columns]; ov=[float(o[k]) for k in columns]
        assert all(math.isfinite(v) for v in nv+ov)
        nv.append(math.hypot(*nv[:3])); ov.append(math.hypot(*ov[:3]))
        row={k:r[k] for k in ('kind','point_id',*coords)}
        for k,a,b in zip(metrics,nv,ov): row.update({f'new_{k}':a,f'g4_{k}':b,f'abs_delta_{k}':abs(a-b)})
        delta.append(row)
    best={k:max(t['abs_delta_'+k] for t in delta) for k in metrics}
    maxima={k:{'max_abs_mps':v,'keys_at_max':[[r['kind'],r['point_id']] for r in delta if r['abs_delta_'+k]==v] if v else 'all'} for k,v in best.items()}
    point_tables[c]=delta
    summary['cases'][c]=dict(points=186,G4_zip=str(archive),G4_sha256=gsha,native_flags_equal_G4=native_same,window=win,geometry=geom,offset_xy_m=ext['offset'],shape_zyx=shape,origin_xyz_m=m['origin_xyz_m'],spacing_xyz_m=m['spacing_xyz_m'],dtype=m['dtype'],maxima=maxima,files=manifest)

for c,delta in point_tables.items():
    with (root/f'{c}_S1_vs_G4.csv').open('x',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(delta[0])); w.writeheader(); w.writerows(delta)
with (root/'validation_815486.json').open('x') as f: json.dump(summary,f,indent=2,allow_nan=False)
print(json.dumps(summary,allow_nan=False))
