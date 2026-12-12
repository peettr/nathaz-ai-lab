#!/usr/bin/env python3
"""Synthetic representative fold checkpoint sizing; no real inputs."""
import gzip
import hashlib
import json
import pickle
from pathlib import Path
import numpy as np
from threadpoolctl import threadpool_limits
import full_v7 as w

rng = np.random.default_rng(719)
def synth(n):
    return w.encode(np.column_stack([rng.integers(0,3,n),rng.uniform(-1,1,(n,6))]),3)

def serialized(x, audit):
    return gzip.compress(pickle.dumps(dict(value=x,access=audit),protocol=5),mtime=0)

x = synth(55000)
y = np.sin(x[:,3]*5)+x[:,4]*x[:,5]+.4*x[:,1]+.25*rng.normal(size=len(x))
bg, probes = synth(1000), synth(63*3)
audit = dict(dev_opened=87,dev_decoded=87,sealed_attempted=0,sealed_opened=0)
model_sizes, attr_sizes = {}, {}
print('Synthetic only; full-size checkpoint payloads, not true data; worker SHA256:',hashlib.sha256(Path(w.__file__).read_bytes()).hexdigest(),flush=True)
with threadpool_limits(1):
    for kind in ('gbm','mlp'):
        model = w.models(w.SEED)[kind]
        params = dict(max_iter=300,max_leaf_nodes=31,min_samples_leaf=20,early_stopping=False) if kind=='gbm' else dict(mlpregressor__alpha=1e-4)
        model = w.fit_counted(model.set_params(**params),x,y)
        payload=serialized(model,audit)
        Path(f'{kind}_model.pkl.gz').write_bytes(payload)
        model_sizes[kind]=Path(f'{kind}_model.pkl.gz').stat().st_size
        print(kind,'model bytes',model_sizes[kind],flush=True)
        vals=np.concatenate([w.exact_shap(model, z, bg, 3) for z in probes.reshape(63,3,-1)]).reshape(63,3,7)
        Path(f'{kind}_attr.pkl.gz').write_bytes(serialized(vals,audit))
        attr_sizes[kind]=Path(f'{kind}_attr.pkl.gz').stat().st_size
        print(kind,'attr bytes',attr_sizes[kind],flush=True)
# Conservative envelope: use larger proxy for every checkpoint, not the average;
# add 100 MB for other retained/staged bytes, plus one largest atomic temp file.
models=140*max(model_sizes.values())
attrs=140*max(attr_sizes.values())
other=100_000_000+max(*model_sizes.values(),*attr_sizes.values())
total=models+attrs+other
print(json.dumps(dict(model_samples_bytes=model_sizes,attribution_samples_bytes=attr_sizes,model_bound_B=models,attribution_bound_B=attrs,other_and_atomic_reserve_B=other,projected_peak_B=total,passes=total<=900_000_000)),flush=True)
assert total<=900_000_000
print('V7_WRITE_PROBE_PASS',flush=True)
