import argparse
import json
import subprocess
import numpy as np
from audit_voxels import ray_mask


def box(lo=(0,0,0), hi=(8,8,8), flip=False):
    x,y,z=lo; X,Y,Z=hi
    v=np.array([(x,y,z),(X,y,z),(X,Y,z),(x,Y,z),(x,y,Z),(X,y,Z),(X,Y,Z),(x,Y,Z)],np.float32)
    quads=[(0,3,2,1),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)]
    return np.array([v[list(t)] for a,b,c,d in quads for t in ((b,c,d),(b,d,a)) if flip] if flip else [v[list(t)] for a,b,c,d in quads for t in ((a,b,c),(a,c,d))])


def fixtures():
    a=box(); b=box(flip=True)
    # Cyclic vertex permutation preserves winding but changes the legacy strict-barycentric ownership.
    a[2]=np.roll(a[2],1,axis=0)
    b[3]=np.roll(b[3],-1,axis=0)
    return {'shared_edge':a, 'duplicate_triangle':np.concatenate([box(),box()[2:4,::-1,:]]), 'opposite_diagonal':b}


def evaluate(name,v,fixed):
    if fixed:
        from replay_fixed import fixed_mask
        mask,meta=fixed_mask(v+np.float32(1), (12,12,12),name)
    else: mask,meta=ray_mask(v,(12,12,12),1)
    holes=int((~mask[2:8,2:8,2:8]).sum())
    return {'fixture':name,'missing_strict_interior':holes,'result':'PASS' if holes==0 else 'FAIL',**meta}

if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('mode',choices=('old','fixed')); a=p.parse_args()
    rows=[evaluate(n,v,a.mode=='fixed') for n,v in fixtures().items()]
    for r in rows: print(json.dumps(r))
    if any(r['result']!='PASS' for r in rows): raise SystemExit(1)
