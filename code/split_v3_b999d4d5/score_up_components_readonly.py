"""Read only the frozen nu=0.1 fields; emit compact JSON to stdout."""
import json
import math
from pathlib import Path
import re

import numpy as np

ROOT = Path('/groups/kareem/[用户]/L22_6/L22_6_T11_private/cal_split_b999d4d5')
GRIDS = (16, 32, 64, 128, 256)
JOBS = {'ref': 1847693, 'direct': 1847695, 'no_cd': 1847697, 'wzero': 1847700}
FIELD = re.compile(rb'internalField\s+nonuniform\s+List<vector>\s+(\d+)\s*\((.*?)\)\s*;', re.S)
TRANS = bytes.maketrans(b'()', b'  ')


def vector(path, size):
    raw = path.read_bytes()
    m = FIELD.search(raw)
    if not m or int(m[1]) != size or not re.search(rb'\bformat\s+ascii\s*;', raw[:m.start()]):
        raise ValueError(f'{path}: unexpected field format or size')
    a = np.fromstring(m[2].translate(TRANS).decode('ascii'), sep=' ')
    if a.size != 3 * size or not np.isfinite(a).all():
        raise ValueError(f'{path}: malformed or non-finite field')
    return a.reshape((size, 3))


def grid(run, arm, n):
    size = 4 * n * n
    case = run / 'cases' / f'n{n}'
    centers = vector(case / '0/C', size)
    i = np.rint(centers[:, 0] * n - 0.5).astype(int)
    j = np.rint(centers[:, 2] * n - 0.5).astype(int)
    idx = i + 4*n*j
    if np.any((i < 0) | (i >= 4*n) | (j < 0) | (j >= n)) or np.unique(idx).size != size:
        raise ValueError(f'{case}: invalid center mapping')
    orig = np.load(case / 'truth_C.npy', allow_pickle=False)
    if not np.allclose(centers, orig[idx], rtol=0, atol=1e-9):
        raise ValueError(f'{case}: center coordinates do not match')
    paths = [case / 'truth_U.npy', case / '0/U', case / '12000/U', case / '24000/U']
    if len({(p.stat().st_dev, p.stat().st_ino) for p in paths}) != len(paths):
        raise ValueError(f'{case}: aliased truth or checkpoint path')
    truth = np.load(paths[0], allow_pickle=False)[idx]
    early, final = [vector(p, size) for p in paths[2:]]
    err = np.linalg.norm(final-truth)
    scale = np.linalg.norm(truth)
    if not np.isfinite([err, scale]).all() or min(err, scale, np.linalg.norm(early-truth)) <= 0:
        raise ValueError(f'{case}: unexpected zero or nonfinite reference difference')
    scored = json.loads((run / f'metrics_n{n}.json').read_text())
    if (scored['arm'], scored['mode'], scored['n'], scored['steps']) != (arm, 'up', n, [12000, 24000]):
        raise ValueError(f'{case}: provenance mismatch')
    if not math.isclose(err/scale, scored['fields']['U']['relative_L2'], rel_tol=1e-9, abs_tol=1e-12):
        raise ValueError(f'{case}: original vector score not reproduced')
    result = {}
    for field, axis in [('U', 0), ('W', 2)]:
        den = np.linalg.norm(truth[:,axis])
        num = np.linalg.norm(final[:,axis]-truth[:,axis])
        if not np.isfinite([den, num]).all() or min(den,num) <= 0:
            raise ValueError(f'{case}: unexpected zero norm for {field}')
        result[field] = (float(num/den), float(np.linalg.norm(final[:,axis]-early[:,axis])/num))
    return result


def main():
    out = {}
    for arm, job in JOBS.items():
        run = ROOT / f'formal_{arm}_up_20261201_01'
        if (run / 'run.exitcode').read_text().strip() != '0':
            raise ValueError(f'{run}: not a successful terminal run')
        data = [grid(run, arm, n) for n in GRIDS]
        out[arm] = {'source_job': job, 'fields': {}}
        for f in ('U','W'):
            errors, drift = map(list, zip(*(x[f] for x in data)))
            adjacent = [math.log2(a/b) for a,b in zip(errors, errors[1:])]
            p = min(adjacent[-2:])
            machine = 3 if p >= 1.8 and errors[-1] <= .01 else (2 if p >= 1.5 or errors[-1] <= .03 else 1)
            out[arm]['fields'][f] = dict(errors=errors, adjacent=adjacent, finest_three_p=p,
                p_margin=p-1.8, checkpoint_drift=drift, threshold_only_level=machine,
                steady=max(drift) < .01, finite_checkpoints=True)
    print(json.dumps(dict(grids=[[4*n,n] for n in GRIDS], snapshot=24000, arms=out), allow_nan=False))


if __name__ == '__main__':
    main()
