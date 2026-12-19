"""Geometry-only native-flags registration adapter. No velocity data read.
For Case A, retain its grid-relative candidate offsets from post_s1_v2.py;
use the BG v4 axis rule for tied maxima. Confirm production adoption separately.
"""
import argparse
from fractions import Fraction
import json
from pathlib import Path
import numpy as np
from scipy import ndimage
from v4_geometry_helpers import components, footprint, labels

LEVELS = {'BG_1H': (2,10,18), 'BG_3H': (2,10,18,40,58),
          'D': (2,10,50,98), 'C_0D': (2,10,18),
          'C_1D': (2,10,18), 'C_2D': (2,10,18,38),
          'A_dx2': (32,), 'A_dx4': (32,)}


def register(case, dims, origin, dx, stl, solid):
    out = {'case':case, 'status':'UNDECIDABLE', 'levels_m':LEVELS[case],
           'candidate_scores':[], 'centroids':[]}
    offsets = [(0,0),(dx,0),(0,dx),(dx,dx)]
    scores = [[0,0] for _ in offsets]
    first = None
    sp = [dx]*3
    for z in LEVELS[case]:
        k = round((z-origin[2])/dx)
        if not (0 <= k < dims[2] and abs(origin[2]+k*dx-z)<1e-8):
            raise ValueError((case, z, 'unrepresented fixed registration height'))
        exp = labels(footprint(stl,z), origin, sp, dims)
        if not exp: raise ValueError((case,z,'empty expected footprint'))
        # Use archived v4 ROI offsets and exclude cells outside the same ROI.
        xlo = max(0,min(i for i,j in exp)-2); xhi = min(dims[0],max(i for i,j in exp)+4)
        ylo = max(0,min(j for i,j in exp)-2); yhi = min(dims[1],max(j for i,j in exp)+4)
        m = solid(k)
        jn, inn = np.nonzero(m[ylo:yhi,xlo:xhi])
        native = set(zip((inn+xlo).tolist(),(jn+ylo).tolist()))
        if first is None: first=exp,m
        for (ox,oy),acc in zip(offsets,scores):
            sx,sy=int(ox/dx),int(oy/dx)
            pred={(i+sx,j+sy) for i,j in exp if i+sx<dims[0] and j+sy<dims[1]}
            n,d = len(pred&native),len(pred|native)
            acc[0]+=n;acc[1]+=d
            out['candidate_scores'].append(dict(z_m=z,offset_xy_m=[ox,oy],intersection=n,union=d))
    qs=[Fraction(a,b) if b else Fraction(0) for a,b in scores]
    out['aggregate_iou']=[dict(offset_xy_m=list(off),intersection=v[0],union=v[1],iou=float(q)) for off,v,q in zip(offsets,scores,qs)]
    best=max(qs); maxima=[off for off,q in zip(offsets,qs) if q==best]
    out['maxima_xy_m']=maxima
    exp,m=first
    # Component ROIs follow the archived v4 +/-2-cell comparison; no velocity-based matching.
    signs=set(); incomplete=False
    for group in components(exp):
        ii=[i for i,j in group]; jj=[j for i,j in group]
        xlo=max(0,min(ii)-2); xhi=min(dims[0],max(ii)+3)
        ylo=max(0,min(jj)-2); yhi=min(dims[1],max(jj)+3)
        jn,inn=np.nonzero(m[ylo:yhi,xlo:xhi]); count=len(inn)
        c=[origin[0]+sum(ii)/len(ii)*dx, origin[1]+sum(jj)/len(jj)*dx]
        native=[origin[0]+(float(inn.mean())+xlo)*dx,origin[1]+(float(jn.mean())+ylo)*dx] if count else None
        delta=[a-b for a,b in zip(native,c)] if native else None
        if delta is None or any(abs(v)<1e-12 for v in delta): incomplete=True
        else: signs.add(tuple(dx if v>0 else 0 for v in delta))
        out['centroids'].append(dict(stl_xy_m=c,native_xy_m=native,delta_xy_m=delta,expected_cells=len(group),native_cells=count))
    if best == 0: out['reason']='no positive IoU'
    elif len(maxima)==1:
        out.update(status='PASS', selected_offset_xy_m=maxima[0], reason='unique IoU maximum')
    elif incomplete or len(signs)!=1: out['reason']='missing, zero, or inconsistent component signs'
    elif next(iter(signs)) not in maxima: out['reason']='centroid direction is not an IoU maximum'
    else: out.update(status='PASS',selected_offset_xy_m=next(iter(signs)),reason='component sign consensus in IoU maximum set')
    return out


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('case_dir',type=Path); a=p.parse_args().case_dir
    cfg=json.loads((a/'production_gate.json').read_text()); dims=cfg['dims_xyz']
    report=json.loads((a/'production_geometry_gate.json').read_text())
    if not report['pass_all']: raise SystemExit('native geometry gate has not passed')
    from production_gate import sha
    flags=a/'production_flags.u8'
    if sha(flags)!=report['native_sha256']: raise SystemExit('native flags differ from gated file')
    m=np.memmap(flags,dtype=np.uint8,mode='r',shape=tuple(reversed(dims)))
    stl,=(a/'proj_temp').glob('*_PF.stl')
    report=register(cfg['case'],dims,[0.,0.,cfg['z0']],cfg['dx'],stl,lambda k:(m[k]&1)!=0)
    report['native_sha256']=sha(flags)
    with (a/'production_registration.json').open('x') as f: json.dump(report,f,indent=2,allow_nan=False)
    print(report['case'],report['status'],report.get('selected_offset_xy_m'),report['reason'])
    return 0 if report['status']=='PASS' else 2

if __name__=='__main__': raise SystemExit(main())
