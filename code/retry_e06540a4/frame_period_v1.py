#!/usr/bin/env python3
"""F001 modal diagnostic; no loads or time histories."""
import argparse
import json
import math
from pathlib import Path

import openseespy.opensees as ops

E = 206e9
H = 3.5
B = 6.0
MASS_PER_SQUARE_M = 1000.0
TARGET_TOL = 0.20
POST_YIELD_RATIO = 0.03


def assemble(n=5, bays=1, inertia_scale=1.0, yielding=False,
             yield_factor=1.0):
    ops.wipe()
    ops.model('basic', '-ndm', 2, '-ndf', 3)
    ops.geomTransf('Linear', 1)
    joint = lambda k, j: 1000 + 10*k + j
    floor_mass = bays * B * B * MASS_PER_SQUARE_M
    for k in range(n+1):
        for j in range(bays+1):
            tag = joint(k, j)
            ops.node(tag, B*j, H*k)
            if k == 0:
                ops.fix(tag, 1, 1, 1)
            else:
                ops.mass(tag, floor_mass/(bays+1), floor_mass/(bays+1), 1e-8)
    # These are explicitly assumed section values; tuning changes both I's equally.
    acol, icol, abeam, ibeam = .03, .00055*inertia_scale, .024, .00040*inertia_scale
    spring_k = 2e10  # both the elastic and initial plastic hinge use identical k
    fy = 3e8 * yield_factor
    ops.uniaxialMaterial('Steel01', 1, fy, spring_k, POST_YIELD_RATIO)
    ops.uniaxialMaterial('Elastic', 2, spring_k)
    spring_mat = 1 if yielding else 2
    eid = 1
    hinges = []

    def hinge(master, aux):
        nonlocal eid
        ops.node(aux, *ops.nodeCoord(master))
        ops.equalDOF(master, aux, 1, 2)
        ops.element('zeroLength', eid, master, aux, '-mat', spring_mat, '-dir', 3)
        hinges.append((master, aux, fy/spring_k))
        eid += 1

    for k in range(1, n+1):
        for j in range(bays+1):
            low, high = joint(k-1,j), joint(k,j)
            if k == 1:
                aux = 100000 + eid
                hinge(low, aux)
                low = aux
            ops.element('elasticBeamColumn', eid, low, high, acol, E, icol, 1)
            eid += 1
        for j in range(bays):
            low, high = joint(k,j), joint(k,j+1)
            al, ah = 100000 + eid, 200000 + eid
            hinge(low, al)
            hinge(high, ah)
            ops.element('elasticBeamColumn', eid, al, ah, abeam, E, ibeam, 1)
            eid += 1
    ops.constraints("Transformation")
    ops.numberer("RCM")
    ops.system("BandGeneral")
    eig = ops.eigen('-genBandArpack', 3)
    if len(eig) != 3 or min(eig) <= 0:
        raise RuntimeError(f'nonpositive/incomplete frame eigenvalues: {eig}')
    periods = [2*math.pi/math.sqrt(x) for x in eig]
    return {'periods_s':periods, 'scale':inertia_scale, 'hinges':hinges,
            'tip_node':joint(n,0), 'yield_moment_Nm':fy,
            'floor_mass_kg':floor_mass}


def main():
    parser = argparse.ArgumentParser(description='F001 modal-only diagnostic')
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    with args.output.open('x', encoding='utf8') as out:
        result = {'geometry': 'F001', 'target_T1_s': 0.5, 'passed': False}
        try:
            initial = assemble()
            scale = (initial['periods_s'][0] / result['target_T1_s'])**2
            final = assemble(inertia_scale=scale)
            error = abs(final['periods_s'][0] / result['target_T1_s'] - 1)
            result.update(initial=initial, adjusted=final, relative_error=error,
                          passed=error <= TARGET_TOL)
        except Exception as exc:
            result['error'] = repr(exc)
            raise
        finally:
            json.dump(result, out, indent=2, allow_nan=False)
            ops.wipe()
    return 0 if result['passed'] else 2


if __name__ == '__main__':
    raise SystemExit(main())
