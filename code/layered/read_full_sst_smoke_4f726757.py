import json
from pathlib import Path
import numpy as np
from grade_T11_v2 import read_vector
from score_fields import FIELDS, read_scalar, relative_l2
from generate_mms import primitive

out={}
for name,model in [('fvmodel','kOmegaSST'),('direct','t11DirectSST')]:
    root=Path('cases')/name
    log=(root/'solve.log').read_text()
    if f'Selecting RAS turbulence model {model}' not in log.splitlines():
        raise ValueError(f'{name}: actual SST model unverified')
    mesh=read_vector(root/'0'/'C',1024)
    i=np.rint(16*mesh[:,0]-.5).astype(int)
    j=np.rint(16*mesh[:,2]-.5).astype(int)
    idx=i+64*j
    if np.any((i<0)|(i>=64)|(j<0)|(j>=16)) or len(set(idx))!=1024 or not np.allclose(mesh,np.load(root/'truth_C.npy',allow_pickle=False)[idx],rtol=0,atol=1e-9):
        raise ValueError(f'{name}: mesh indexing mismatch')
    x,z=mesh[:,0],mesh[:,2]
    u,w,k,o = [np.broadcast_to(f[0],x.shape) for f in primitive()(x,z)]
    exact=dict(U=np.column_stack([u,np.zeros_like(u),w]),k=k,omega=o)
    if not np.allclose(exact['U'],np.load(root/'truth_U.npy',allow_pickle=False)[idx],rtol=1e-12,atol=1e-12):
        raise ValueError(f'{name}: analytic field mismatch')
    row={}
    for key in FIELDS:
        a=(read_vector if key=='U' else read_scalar)(root/'30'/key,1024)
        r=relative_l2(a,exact[key]); row[key]=r
        if not np.isfinite(r) or r<=0:
            raise ValueError(f'{name}: baseline equals solution or non-finite {key}')
    out[name]=dict(relative_L2=row, bounding_log_lines=[l for l in log.splitlines() if 'bounding ' in l],scope='30-step integration only')
print(json.dumps(out,indent=2,allow_nan=False))
