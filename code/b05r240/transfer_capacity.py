"""Capacity rule for the v2 geometry, independent of stiffness and solver state.
Inputs must be paired elastic M demand peaks at the x1.0 calibration load.
Do not pass transfer hinges into the ordinary-reference input. Missing
references fail closed; the caller must record their IDs and provenance.
"""
from math import isfinite
from statistics import median


def capacities(transfer_demand_Nm, ordinary_demand_to_yield):
    d = tuple(transfer_demand_Nm)
    r = tuple(ordinary_demand_to_yield)
    if not r:
        raise ValueError('ordinary beam reference set empty')
    if not d or any(not isfinite(x) or x < 0 for x in r) or any(not isfinite(x) or x <= 0 for x in d):
        raise ValueError('nonfinite or nonpositive capacity input')
    ref = median(r)
    if ref <= 0:
        raise ValueError('nonpositive reference median')
    out = tuple(x/ref for x in d)
    if any(not isfinite(x) or x <= 0 for x in out):
        raise ValueError('invalid yield moment')
    return ref, out


def selftest():
    r, out = capacities([12.,24.], [1.,2.,3.])
    assert (r,out) == (2.,(6.,12.))
    for d, ref in [([12.], []), ([12.], [0.]), ([0.], [3.])]:
        try:
            capacities(d, ref)
        except ValueError:
            continue
        raise AssertionError('expected ValueError')
    print('4/4 scalar fixtures passed (no OpenSees solve)')


if __name__ == '__main__':
    selftest()
