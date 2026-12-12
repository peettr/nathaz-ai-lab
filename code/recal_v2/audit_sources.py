#!/usr/bin/env python3
"""Evaluate analytic terms in the private CRC calibration job, not on 工作站."""
import json
import numpy as np
from generate_mms import evaluate, primitive


def audit(n=128):
    x, z = np.meshgrid((np.arange(4*n)+.5)/n, (np.arange(n)+.5)/n)
    ref, no_cd, wzero = (evaluate(x,z,v) for v in ('ref','no_cd','wzero'))
    prim = primitive()(x,z)
    metrics = {}
    norm = lambda a: float(np.linalg.norm(np.ravel(a))/np.sqrt(x.size))
    for i, key in enumerate(('Su','Sw','Sk','Somega')):
        rms = norm(ref[key])
        transport = norm(ref['W']*prim[i][2])
        actual = norm(ref[key]-wzero[key])
        metrics[key] = {'full_rms': rms, 'vertical_advection_rms': transport,
                        'omission_rms': actual, 'vertical_fraction': transport/rms,
                        'omission_fraction': actual/rms}
    cd = norm((1-ref['F1'])*ref['CD'])
    assert np.allclose(no_cd['Somega']-ref['Somega'], (1-ref['F1'])*ref['CD'])
    return {'nz': n, 'nx':4*n, 'terms': metrics,
            'cross_diffusion_rms': cd, 'cross_diffusion_fraction':cd/metrics['Somega']['full_rms'],
            'vertical_horizontal_max':float(np.max(np.abs(ref['W']/ref['U']))),
            'divergence_max':float(np.max(np.abs(ref['div']))), 'k_min':float(np.min(ref['k'])),
            'omega_min':float(np.min(ref['omega'])), 'U_min':float(np.min(ref['U'])),
            'wall_W_max':max(float(np.max(np.abs(primitive()(x[0], np.full_like(x[0], w))[1][0]))) for w in (0.,1.))}


if __name__ == '__main__':
    print(json.dumps(audit(),indent=2,allow_nan=False))
