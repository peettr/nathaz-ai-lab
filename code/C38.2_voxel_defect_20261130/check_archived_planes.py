"""Compare all five archived planes, including their actual low/high AND rule."""
from audit_voxels import *

base=ROOT/'C38.2_caseD_bg'
rows=[]
for case,d,pre,zipstem in [('BG_1H','BG_1H_v4_20261115_1050','bg','BG_1H_v4'),('BG_3H','BG_3H_v4_20261115_1050','bg','BG_3H_v4'),('CaseD','CaseD_v3_20261115_1001','cased','caseD')]:
    p=base/d; ar=p/(zipstem+'_result.zip');v=stl(p/(pre+'_stage.tar.gz'));dims,o,dx,_,g=archive(ar);m,_=ray_mask(v,dims,dx)
    with zipfile.ZipFile(ar) as z, np.load(io.BytesIO(z.read('planes_1_2_3_5_10m.npz'))) as planes:
        for agl in (1,2,3,5,10):
            q=(g+agl-o[2])/dx; k=int(np.floor(q)); frac=q-k
            pred=(m[k]|m[k+1]) if frac else m[k];a=planes[f'fluid_agl_{agl}m']<=.5
            rows.append(dict(case=case,agl_m=agl,k0=k,k1=k+1 if frac else k,combined_mask=bool(frac),**compare(pred,a)))
with (OUT/'all_archived_planes.csv').open('x') as f:
    w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
print('archived samples',sum(r['cells'] for r in rows),'xor',sum(r['xor'] for r in rows)); print(*rows,sep='\n')
