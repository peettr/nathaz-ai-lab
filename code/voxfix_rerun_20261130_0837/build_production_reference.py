"""Independent production reference, with source-derived boundary overlays.
Run in the case directory before invoking the solver. Does not run FluidX3D.
"""
import argparse
import hashlib
import json
from pathlib import Path
import numpy as np
from audit_voxels import stl
from section_oracle import reference
from production_gate import sha


def prepare(case, inventory, target):
    entry, = [x for x in inventory['cases'] if x['case'] == case]
    for rel, digest in entry['deck_inputs_sha256'].items():
        if sha(target / rel) != digest:
            raise ValueError(f'{case}: changed deck input {rel}')
    mesh, = (target / 'proj_temp').glob('*_PF.stl')
    dims = tuple(entry['candidate_allocation_xyz'])
    nx, ny, nz = dims
    dx = entry['dx']
    g = entry['ground_index_from_deck']
    if not 0 <= g < nz-1:
        raise ValueError(f'invalid flat ground index {g}')
    v = stl(mesh)
    scale = np.float32(nx) / np.float32(np.ptp(v[:,:,0]))
    if not np.isclose(scale, 1/dx, rtol=2e-6):
        raise ValueError(f'{case}: scale mismatch {scale}')
    z0 = float(v[:,:,2].min())
    v *= scale
    v += np.float32(1) - v.min((0,1))
    m = reference(v, dims)
    core_nz = entry['dims_xyz'][2]
    core_sha = hashlib.sha256(memoryview(m[:core_nz]).cast('B')).hexdigest()
    if core_sha != entry['core_mask_sha256']:
        raise ValueError(f'{case}: independent core SHA differs from preflight')
    # setup.cpp:6075 strict interior fill only on Case C; boundary rule
    # at 5951–5973 uses <=. Equilibrium/outlet flags do not imply TYPE_S.
    if case.startswith('C_'):
        m[:int(np.ceil(g))] = True
    m[0] = True
    stop = int(np.floor(g))+1
    for k in range(stop):
        m[k,:,[0,-1]] = True
        m[k,[0,-1],:] = True
    p = target/'reference_solid.npy'
    with p.open('xb') as f:
        np.save(f, m, allow_pickle=False)
    cfg = dict(case=case, dims_xyz=dims, dx=dx, z0=z0, ground=z0+g*dx,
               core_sha256=core_sha, reference_sha256=sha(p),
               ground_index=g, flat_fill=case.startswith('C_'))
    with (target/'production_gate.json').open('x') as f:
        json.dump(cfg,f,indent=2,allow_nan=False)
    return cfg


if __name__ == '__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('case'); p.add_argument('inventory',type=Path); p.add_argument('target',type=Path)
    a=p.parse_args()
    print(json.dumps(prepare(a.case,json.loads(a.inventory.read_text()),a.target)))
