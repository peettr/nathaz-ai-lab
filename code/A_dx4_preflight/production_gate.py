"""Native pre-step check: independent absolute STL mask plus observed interfaces."""
import csv, hashlib, json
from pathlib import Path
import numpy as np
from validate_geometry import verify_mask

def sha(path):
    h=hashlib.sha256()
    with Path(path).open('rb') as f:
        for b in iter(lambda:f.read(1<<20),b''):h.update(b)
    return h.hexdigest()

def interfaces(s, dx, z0, g):
    z,y,x=np.nonzero(s[g+1:]); assert z.size
    assert z.min()==0
    ym,yM,xm,xM=map(int,(y.min(),y.max(),x.min(),x.max()))
    top=int(z.max())+g+1
    assert s[g+1:top+1,ym:yM+1,xm:xM+1].all(), 'incomplete solid block'
    assert s[g,(ym+yM)//2,(xm+xM)//2], 'detached building'
    ground=s[g,1:-1,1:-1].copy(); ground[ym-1:yM,xm-1:xM]=False
    assert ground.any() and not (ground & s[g+1,1:-1,1:-1]).any(), 'no supported open ground'
    # Numerical faces are halfway between neighbouring labelled lattice sites.
    return dict(x_minus=xm*dx-dx/2,x_plus=xM*dx+dx/2,y_minus=ym*dx-dx/2,y_plus=yM*dx+dx/2,ground=z0+(g+.5)*dx,roof=z0+(top+.5)*dx)

def main():
    e={'pass_all':False}
    try:
        cfg=json.loads(Path('production_gate.json').read_text()); nx,ny,nz=cfg['dims_xyz']; dx=cfg['dx']; z0=cfg['z0']; g=int(cfg['ground_index']); assert cfg['case']==f'A_dx{dx:g}' and (dx in (2,4))
        native=Path('production_flags.u8'); rp=Path('reference_solid.npy'); ref=np.load(rp,mmap_mode='r',allow_pickle=False); assert ref.dtype==np.bool_ and ref.shape==(nz,ny,nx) and native.stat().st_size==nx*ny*nz
        e.update(native_sha256=sha(native), reference_sha256=sha(rp)); assert e['reference_sha256']==cfg['reference_sha256']
        s=(np.memmap(native,dtype='u1',mode='r',shape=ref.shape)&1)!=0
        report,rows=verify_mask(cfg['case'],s,ref,z0,dx,cfg['ground']); mask_ok=report.pop('pass_all'); e.update(report,independent_mask_pass=mask_ok)
        with Path('production_geometry_layers.csv').open('x') as f:
            w=csv.DictWriter(f,list(rows[0])); w.writeheader(); w.writerows(rows)
        label=interfaces(s,dx,z0,g); physical={k:v-dx/2 for k,v in label.items()}; e.update(interface_labels_m=label,interface_real_m=physical)
        e['allocated_dims_xyz']=[nx,ny,nz]
        e['allocated_center_real_m']=[(a-dx/2,a+(n-1.5)*dx) for a,n in zip((0,0,z0),(nx,ny,nz))]
        e['allocated_outer_real_m']=[(a-dx,a+(n-1)*dx) for a,n in zip((0,0,z0),(nx,ny,nz))]
        e['pass_all']=mask_ok and physical==dict(x_minus=336,x_plus=368,y_minus=336,y_plus=368,ground=0,roof=64)
    except Exception as exc:
        e['error']=repr(exc)
    with Path('production_geometry_gate.json').open('x') as f:json.dump(e,f,indent=2,allow_nan=False)
    print(json.dumps(e),flush=True); return 0 if e['pass_all'] else 2

if __name__=='__main__': raise SystemExit(main())