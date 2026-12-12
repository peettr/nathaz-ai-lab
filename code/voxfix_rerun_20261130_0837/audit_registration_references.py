"""Replay archived registration code on expected masks; no flow data."""
import importlib
import json
import shutil
import tempfile
from pathlib import Path
from types import SimpleNamespace
import numpy as np
from build_production_reference import prepare

R = Path(__file__).resolve().parent


def main():
    import sys
    bg_root = R.parent/'C38.2_caseD_bg/BG_3H_v4_20261115_1050'
    c_root = R.parent/'C38.2_caseC/run_20261128_2141_v7'
    sys.path[:0] = [str(bg_root), str(c_root)]
    bg = importlib.import_module('v4_alignment')
    c = importlib.import_module('extract_caseC')
    inv = json.loads((R/'REFERENCE_PACKAGING_INVENTORY_1130.json').read_text())
    for case in ('BG_1H','BG_3H','D','C_0D','C_1D','C_2D'):
        with tempfile.TemporaryDirectory(prefix='registration_ref_', dir=R) as tmp:
            d = Path(tmp)
            shutil.copytree(R/'decks_frozen'/case, d, dirs_exist_ok=True)
            cfg = prepare(case, inv, d)
            m = np.load(d/'reference_solid.npy', mmap_mode='r')
            dims, o, sp = cfg['dims_xyz'], [0.,0.,cfg['z0']], [cfg['dx']]*3
            stl, = (d/'proj_temp').glob('*.stl')
            def fluid(i,j,k): return not bool(m[k,j,i])
            def vtk(_):
                handle = SimpleNamespace(close=lambda: None)
                return handle,handle,dims,o,sp,fluid,None
            field = SimpleNamespace(dims=dims,origin=o,spacing=sp,path=d/'reference_solid.npy',
                value=lambda name,i,j,k: float(fluid(i,j,k)))
            try:
                if case.startswith('C_'):
                    info = c.register(field, stl, case[2:]); print(case,'C-v7 PASS',info['selected_offset_xy_m'],flush=True)
                else:
                    off = bg.register(stl,vtk,None,d,'CaseD' if case=='D' else case)
                    print(case,'BG-v4 PASS',off,flush=True)
            except Exception as exc:
                print(case,'FAIL',type(exc).__name__,str(exc)[:800],flush=True)
    print('Geometry-only reference replay; no native flags or solver used.')

if __name__=='__main__': main()
