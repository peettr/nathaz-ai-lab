"""Geometry-only registration of Case A on actual lattice centers.
The independently rasterized absolute STL mask is checked against this native
mask before scoring offsets; no velocity file is opened here.
"""
import json,sys
from pathlib import Path
import numpy as np
from production_gate import sha

def main(a):
    cfg=json.loads((a/'production_gate.json').read_text()); nx,ny,nz=cfg['dims_xyz']; dx=cfg['dx']; g=cfg['ground_index']; z0=cfg['z0']
    gate=json.loads((a/'production_geometry_gate.json').read_text()); assert gate['pass_all']
    nf=a/'production_flags.u8'; rf=a/'reference_solid.npy'; assert sha(nf)==gate['native_sha256'] and sha(rf)==gate['reference_sha256']
    native=np.memmap(nf,dtype='u1',mode='r',shape=(nz,ny,nx)); ref=np.load(rf,mmap_mode='r',allow_pickle=False)
    scores=[]
    # Include negative controls; no wrap or extrapolation is used.
    for sy in (-1,0,1):
        for sx in (-1,0,1):
            it=un=0
            for z in (16.,32.,48.):
                k=round((z-z0)/dx); exp=ref[k]; obs=(native[k]&1)!=0
                assert exp.any() and obs.any() and k>g
                t=np.zeros_like(exp); y,x=np.where(exp); yy=y+sy; xx=x+sx
                assert np.all((yy>=0)&(yy<ny)&(xx>=0)&(xx<nx)); t[yy,xx]=True
                it+=int((t&obs).sum()); un+=int((t|obs).sum())
            scores.append(dict(offset_xy_m=[sx*dx,sy*dx],intersection=it,union=un,iou=it/un))
    best=max(q['iou'] for q in scores); winners=[q['offset_xy_m'] for q in scores if q['iou']==best]; ok=winners==[[0,0]] and best==1
    report=dict(case=cfg['case'],status='PASS' if ok else 'FAIL',selected_offset_xy_m=winners[0] if len(winners)==1 else None,levels_label_m=[16,32,48],levels_real_m=[z-dx/2 for z in (16,32,48)],aggregate_iou=scores,maxima_xy_m=winners,native_sha256=gate['native_sha256'],reference_sha256=gate['reference_sha256'])
    with (a/'production_registration.json').open('x') as f:json.dump(report,f,indent=2,allow_nan=False)
    print(cfg['case'],report['status'],winners,flush=True); return 0 if ok else 2

if __name__=='__main__':raise SystemExit(main(Path(sys.argv[1])))
