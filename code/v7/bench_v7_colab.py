#!/usr/bin/env python3
"""Timing-only synthetic microbenchmark. No dataset paths or real inputs."""
import gzip
import json
import os
import pickle
import platform
import time
from pathlib import Path
import numpy as np
from threadpoolctl import threadpool_limits, threadpool_info
import full_v7 as w


def main():
    rng = np.random.default_rng(719)
    def tx(n):
        return w.encode(np.column_stack([rng.integers(0, 3, n),rng.uniform(-1, 1, (n, 6))]), 3)
    x = tx(55000)
    target = np.sin(x[:,3]*5)+x[:,4]*x[:,5]+.4*x[:,1]+.25*rng.normal(size=len(x))
    background, probes = tx(1000), tx(9)
    stats = {}
    def timed(name, fn):
        t = time.monotonic(); c = time.process_time(); out = fn()
        stats[name] = {'wall_s':time.monotonic()-t,'cpu_s':time.process_time()-c}
        Path('timing.json').write_text(json.dumps(dict(stats=stats, fit_rows=len(x)), indent=2))
        print(name, stats[name], flush=True)
        return out
    with threadpool_limits(1):
        print(platform.platform(), os.cpu_count(), threadpool_info(), flush=True)
        gbm = timed('gbm_fit',lambda:w.fit_counted(w.models(w.SEED)['gbm'].set_params(max_iter=300,max_leaf_nodes=31,min_samples_leaf=20,early_stopping=False),x,target))
        mlp = timed('mlp_fit',lambda:w.fit_counted(w.models(w.SEED)['mlp'].set_params(mlpregressor__alpha=1e-4),x,target))
        summary = timed('kmeans',lambda:w.summarize_background(background,3,float('inf')))
        for kind, model in [('gbm',gbm),('mlp',mlp)]:
            for i in range(3):
                z = probes[i*3:i*3+3]
                timed(f'{kind}_exact_{i}',lambda:w.exact_shap(model,z,background,3))
                timed(f'{kind}_alternate_{i}',lambda:w.tree_path_shap(model,z,3,float('inf')) if kind=='gbm' else w.kernel_shap(model,z,summary,3,float('inf')))
            payload = timed(f'{kind}_compress',lambda:gzip.compress(pickle.dumps(model,protocol=5),mtime=0))
            stats[kind+'_details'] = {'checkpoint_bytes':len(payload),'iterations':int(model.n_iter_ if kind=='gbm' else model[-1].n_iter_), 'convergence_warnings':model.convergence_warning_count_}
    Path('timing.json').write_text(json.dumps(dict(stats=stats,fit_rows=len(x),probes_per_region=3),indent=2))
    print('TIMING_COMPLETE',flush=True)

if __name__=='__main__': main()
