"""CRC read-only: bracket omega internal-face Pe at observed bound cells."""
import json
import re
from pathlib import Path
import numpy as np

root = Path('/groups/kareem/[用户]/L22_6/L22_6_T11_private/cal_split_b999d4d5/kw_ref_diag_20261201_01')


def read_field(path, kind, width=1):
    match = re.search(r'\binternalField\s+nonuniform\s+List<' + kind + r'>\s*(\d+)\s*\(\s*(.*?)\s*\)\s*;', path.read_text(), re.S)
    if not match:
        raise ValueError(f'missing ASCII field: {path}')
    values = np.fromstring(match[2].replace('(', ' ').replace(')', ' '), sep=' ')
    if values.size != int(match[1])*width or not np.isfinite(values).all():
        raise ValueError(f'invalid field: {path}')
    return values.reshape(-1, width) if width != 1 else values


def labels(path):
    tail = path.read_text().split('}', 1)[1]
    m = re.search(r'(?m)^\s*(\d+)\s*\(\s*([\d\s]+)\)', tail)
    if not m:
        raise ValueError(f'missing label list: {path}')
    a = np.fromstring(m[2], dtype=np.int64, sep=' ')
    if a.size != int(m[1]):
        raise ValueError(f'invalid label list: {path}')
    return a


def audit(n):
    case = root / f'cases/n{n}'
    snap = case / '72000'
    phy = (case / 'constant/physicalProperties').read_text()
    nu = float(re.search(r'\bnu\s*\[[^\]]+\]\s*([0-9.eE+-]+)\s*;', phy)[1])
    nut = read_field(snap/'nut', 'scalar')
    C = read_field(case/'0/C', 'vector', 3)
    phi = read_field(snap/'phi', 'scalar')
    mesh = case/'constant/polyMesh'
    nb = labels(mesh/'neighbour')
    own = labels(mesh/'owner')[:len(nb)]
    if len(phi) != len(nb) or len(nut) != len(C) or (nut < 0).any():
        raise ValueError('flux/mesh size mismatch or negative nut')
    dims = np.load(case/'truth_C.npy').shape
    dx, dz = 4/(4*n), 1/n
    if not (np.isclose(np.max(C[:,0])-np.min(C[:,0]), 4-dx) and np.isclose(np.max(C[:,2])-np.min(C[:,2]), 1-dz) and np.allclose(C[:,1],.005) and len(C)==4*n*n):
        raise ValueError(f'unexpected grid geometry: {dims}')
    delta = np.abs(C[own]-C[nb]); along_x = delta[:,0] > 1e-10
    d = np.where(along_x, dx, dz)
    area = .01*np.where(along_x, dz, dx)
    if not (np.allclose(delta[:,0], np.where(along_x, dx, 0)) and np.allclose(delta[:,2], np.where(along_x, 0, dz))):
        raise ValueError('not an orthogonal uniform mesh')
    nut_face = .5*(nut[own]+nut[nb])
    marked = set()
    with (case/'solve.log').open() as log:
        for line in log:
            if 'T11_BOUND_CELL time=72000 field=omega cell=' in line:
                marked.add(int(line.split('cell=',1)[1].split()[0]))
    if len(marked)!={16:30,32:50}[n] or min(marked)<0 or max(marked)>=len(C):
        raise ValueError('unexpected omega marked cells')
    mask = np.isin(own,sorted(marked)) | np.isin(nb,sorted(marked))
    def summary(m):
        ans = {}
        for name, alpha in [('lower',.856),('upper',.5)]:
            a = (np.abs(phi)*d/(area*(nu+alpha*nut_face)))[m]
            ans[name] = {'p05_median_p95_max':np.percentile(a,[5,50,95,100]).tolist(), 'fraction_gt_2':float(np.mean(a>2)), 'count':int(a.size)}
        return ans
    return {'marked_cells':len(marked),'incident_internal_faces':summary(mask),'all_internal_faces':summary(np.ones(len(nb),bool))}

print(json.dumps({str(n):audit(n) for n in (16,32)},allow_nan=False))
