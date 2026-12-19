"""Geometry-only reference timing from the eight exact staged STL files; no CFD run."""
import csv
import hashlib
import json
from pathlib import Path
import re
import time

import numpy as np
from audit_voxels import stl
from section_oracle import reference

root = Path(__file__).resolve().parent
names = ['BG_1H','BG_3H','D','C_0D','C_1D','C_2D','A_dx2','A_dx4']
budgets = list(csv.DictReader((root/'RERUN_PLAN.csv').open()))
manifest = json.loads((root/'DECK_SHA.json').read_text())
with (root/'REFERENCE_PREFLIGHT.jsonl').open('x', buffering=1) as out:
    for name, row in zip(names, budgets, strict=True):
        d = root/'decks_frozen'/name
        for rel, expected in manifest[name]['files'].items():
            assert hashlib.sha256((d/rel).read_bytes()).hexdigest() == expected, (name, rel)
        deck, = d.glob('*.luwpf')
        stlfile, = (d/'proj_temp').glob('*_PF.stl')
        dx = float(re.search(r'(?m)^cell_size\s*=\s*([\d.]+)',deck.read_text())[1])
        dims = tuple(map(int,re.search(r'=\s*(\d+)×(\d+)×(\d+)',row['core_grid_formula']).groups()))
        started = time.monotonic()
        v = stl(stlfile)
        scale = np.float32(dims[0])/np.float32(np.ptp(v[:,:,0]))
        assert np.isclose(scale,1/dx,rtol=2e-6), (name, dims, scale, dx)
        v *= scale
        v += np.float32(1)-v.min((0,1))
        m = reference(v,dims)
        result = dict(case=name,dims_xyz=dims,dx=dx,steps=int(row['steps']),reference_seconds=time.monotonic()-started,core_solid_counts=m.sum(axis=(1,2)).tolist(),core_mask_sha256=hashlib.sha256(memoryview(m).cast('B')).hexdigest(),scope='independent STL sections only; no BC overlays or native flags')
        line=json.dumps(result);out.write(line+'\n'); print(name, 'reference_s', result['reference_seconds'], flush=True)
