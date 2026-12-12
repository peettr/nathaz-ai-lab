"""Same-node repeat: no solver instrumentation; large arrays stay on node scratch."""
import csv
import hashlib
import json
import os
import platform
from pathlib import Path
import sys

import numpy as np


def digest(path):
    with Path(path).open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def write(path, obj):
    with Path(path).open('x') as f:
        json.dump(obj, f, indent=2, allow_nan=False)


def compare(a, b):
    if a.dtype != np.float64 or b.dtype != a.dtype or a.shape != b.shape:
        raise ValueError('incompatible output')
    if not np.isfinite(a).all() or not np.isfinite(b).all():
        raise ValueError('nonfinite output')
    bad = np.flatnonzero(a.ravel().view(np.uint64) != b.ravel().view(np.uint64))
    return dict(bitwise_equal=not bad.size, mismatches=int(bad.size),
                first_flat_index=int(bad[0]) if bad.size else None,
                max_abs=float(np.max(np.abs(a-b))))


def run(mode):
    if mode == 'compare':
        runs = [json.loads(Path(f'{k}.json').read_text()) for k in ('a','b')]
        if runs[0]['input'] != runs[1]['input'] or runs[0]['environment'] != runs[1]['environment']:
            raise RuntimeError('paired inputs/environment not identical')
        results = {name:compare(*(np.load(f'{k}_{name}.npy',allow_pickle=False) for k in ('a','b')))
                   for name in ('roof','peak','trajectory')}
        write(Path(os.environ['PILOT_ROOT'])/'repeat_result.json',dict(results=results,runs=runs))
        return
    import pilot as ref
    import scipy
    with open('geometry_manifest.csv', newline='') as f:
        row, = [r for r in csv.DictReader(f) if r['geometry_id']=='F178']
    with open('wind_seeds.csv', newline='') as f:
        seed, = [int(r['seed']) for r in csv.DictReader(f) if r['geometry_id']=='F178' and r['wind_index']=='1']
    assert seed == 26331781
    source = Path('F178_original.json')
    meta = json.loads(source.read_text())
    _,graph,_,nodes,_,_,p,s = ref.setup(row)
    assert s == meta['section_scale']
    np.testing.assert_allclose(p,meta['periods_s'],rtol=1e-10,atol=0)
    # Freeze Rayleigh coefficients from the archived periods, identical in both processes.
    w1,_,w3 = 2*np.pi/np.asarray(meta['periods_s']); beta=.04/(w1+w3); alpha=beta*w1*w3
    if mode == 'prepare':
        raw=ref.force_data('wind',ref.load_wind(),None,graph,nodes,None)
        vals,_,_=ref.wind_sample(raw,np.array([graph['xy'][j][1] for j in nodes]),ref.DT,seed,band_values=True)
        assert vals.shape==(300001,len(nodes)) and np.isfinite(vals).all()
        np.save('wind.npy',vals,allow_pickle=False)
        write('wind_meta.json',dict(sha256=digest('wind.npy'),seed=seed))
        return
    if mode not in ('a','b'):
        raise ValueError(mode)
    loadsha=digest('wind.npy'); assert loadsha==json.loads(Path('wind_meta.json').read_text())['sha256']
    vals=np.load('wind.npy',allow_pickle=False)
    caps={int(k):v for k,v in meta['hinge_yield_Nm'].items()}
    _,x,online,seconds,info=ref.simulate(graph,nodes,alpha,beta,vals,'WIND',caps,meta['damper'],keep=True)
    assert np.isfinite(x).all() and np.array_equal(online,ref.peak(x))
    n=len(nodes)
    arrays={'roof':x[:,n-1],'peak':online[n:2*n],'trajectory':x}
    for name,array in arrays.items():
        np.save(f'{mode}_{name}.npy',array,allow_pickle=False)
    environment=dict(node=platform.node(),python=platform.python_version(),numpy=np.__version__,scipy=scipy.__version__,opensees=ref.ops.version(),threads={k:os.environ[k] for k in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','PYTHONHASHSEED')},opensees_binary_sha256=digest(ref.ops.__file__),lapack_config=str(getattr(np.__config__,'CONFIG',None)))
    write(f'{mode}.json',dict(input=dict(source_sha=digest(source),wind_sha=loadsha,seed=seed,section_scale=s,rayleigh=[alpha,beta],dt=ref.DT,damper=meta['damper']),environment=environment,seconds=seconds,peaks=arrays['peak'].tolist(),sha={name:digest(f'{mode}_{name}.npy') for name in arrays},**info))


if __name__=='__main__':
    run(sys.argv[1])
