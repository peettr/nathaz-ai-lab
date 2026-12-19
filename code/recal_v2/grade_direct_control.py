#!/usr/bin/env python3
"""Score equation-injection control with the same field norm and v2 classifier."""
import json
import os
import re
import subprocess
import sys
from pathlib import Path

import numpy as np
from grade_T11 import LEVELS, classify, read_vector


def main():
    root = Path(sys.argv[1]).resolve()
    grids = []
    errors = []
    for n in LEVELS:
        case = root / 'cases' / f'n{n}'
        def run(args, log, limit):
            with (case / log).open('xb') as output:
                subprocess.run(args, cwd=case, stdout=output, stderr=subprocess.STDOUT,
                               timeout=limit, check=True, env=os.environ)
        run(['blockMesh'], 'blockMesh.log', 300)
        run(['checkMesh'], 'checkMesh.log', 300)
        assert 'Mesh OK' in (case/'checkMesh.log').read_text()
        run(['postProcess', '-func', 'writeCellCentres', '-time', '0'], 'cellCentres.log', 300)
        truth = np.load(case/'truth_U.npy', allow_pickle=False)
        centres = np.load(case/'truth_C.npy', allow_pickle=False)
        assert truth.shape == (4*n*n, 3) and np.all(np.isfinite(truth)) and np.linalg.norm(truth) > 0
        actual = read_vector(case/'0'/'C', len(truth))
        ix = np.rint(n*actual[:, 0]-.5).astype(int)
        iz = np.rint(n*actual[:, 2]-.5).astype(int)
        assert not np.any((ix<0)|(ix>=4*n)|(iz<0)|(iz>=n))
        idx = ix + 4*n*iz
        assert len(set(idx)) == len(truth) and np.allclose(actual, centres[idx], rtol=0, atol=1e-9)
        run([str(root/'bin'/'t11DirectFoam')], 't11DirectFoam.log', 3000)
        log = (case/'t11DirectFoam.log').read_text(errors='replace')
        assert re.search(r'^End\s*$', log, re.M) and 'Selecting RAS turbulence model t11DirectSST' in log
        final = str(json.loads((case/'case_meta.json').read_text())['endTime'])
        calculated = read_vector(case/final/'U', len(truth))
        error = float(np.linalg.norm(calculated-truth[idx])/np.linalg.norm(truth))
        errors.append(error)
        grids.append(dict(nz=n,nx=4*n,final=final))
        print(f'grid={n} e_L2={error:.17g}', flush=True)
    result = dict(status='scored', deliverable=True, grids=grids, implementation='direct_equation_control', **classify(errors))
    with (root/'grade.json').open('x') as output:
        json.dump(result, output, indent=2, allow_nan=False)
        output.write('\n')


if __name__ == '__main__':
    main()
