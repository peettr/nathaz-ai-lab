"""Exercise the production-reference adapter and pre-step mask gate, without a solver.
This is a sub-chain test, not the eight-case production worker dry run.
"""
import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
import numpy as np
from build_production_reference import prepare

R = Path(__file__).resolve().parent
INV = json.loads((R/'REFERENCE_PACKAGING_INVENTORY_1130.json').read_text())


def check(label, corrupt):
    with tempfile.TemporaryDirectory(prefix='gate_chain_', dir=R) as name:
        d = Path(name)
        shutil.copytree(R/'decks_frozen/C_0D', d, dirs_exist_ok=True)
        cfg = prepare('C_0D', INV, d)
        flags = np.asarray(np.load(d/'reference_solid.npy'), dtype=np.uint8)
        if corrupt:
            # Add a solid away from the existing footprint at the top of this column.
            assert flags[-1,flags.shape[1]//2,flags.shape[2]//2] == 0
            flags[-1,flags.shape[1]//2,flags.shape[2]//2] = 1
        p = d/'production_flags.u8'
        p.write_bytes(flags.tobytes(order='C'))
        # Satisfy the exact filenames and case-directory cwd expected by the setup hook.
        for n in ('production_gate.py','validate_geometry.py','audit_voxels.py'):
            shutil.copyfile(R/n,d/n)
        result = subprocess.run([sys.executable,'production_gate.py'],cwd=d,
                                capture_output=True,text=True,check=False)
        print(label, 'solver_stub_flags_sha256',hashlib.sha256(p.read_bytes()).hexdigest(),
              'reference_sha256',cfg['reference_sha256'],'exit',result.returncode)
        print(result.stdout,result.stderr,sep='')
        report=json.loads((d/'production_geometry_gate.json').read_text())
        if corrupt:
            assert result.returncode == 2 and report['pass_all'] is False
            assert report['height_wrong_columns'] == report['exterior_or_perimeter_errors'] == 1
        else:
            assert result.returncode == 0 and report['pass_all'] is True
        print('pre-step decision:', 'NO_SOLVE' if result.returncode else 'ALLOW_SOLVER_STUB')


if __name__=='__main__':
    check('good', False)
    check('bad_top', True)
