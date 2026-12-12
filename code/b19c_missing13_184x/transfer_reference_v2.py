"""Select the approved nearest ordinary levels and apply the capacity rule.
Input records are per beam end, from the paired x1.0 linear earthquake.
No changes to geometry, elastic stiffness, damping or sample membership.
"""
from transfer_capacity import capacities


def design(rows, transfer_level):
    rows = list(rows)
    keys = [r['end_id'] for r in rows]
    if len(keys) != len(set(keys)):
        raise ValueError('duplicate beam end')
    blocked = {transfer_level} | {r['floor'] for r in rows if r['transfer']}
    ordinary = [r for r in rows if not r['transfer'] and r['floor'] not in blocked]
    lower = [r['floor'] for r in ordinary if r['floor'] < transfer_level]
    upper = [r['floor'] for r in ordinary if r['floor'] > transfer_level]
    if not lower or not upper:
        raise ValueError('missing ordinary beam reference below or above transfer')
    levels = (max(lower), min(upper))
    reference = [r for r in ordinary if r['floor'] in levels]
    transfer = [r for r in rows if r['transfer'] and r['floor'] == transfer_level]
    if len(transfer) != 4:
        raise ValueError('expected four beam ends for two transfer beam segments')
    if any(r['ordinary_yield_Nm'] <= 0 for r in reference):
        raise ValueError('nonpositive ordinary beam yield moment')
    target, new = capacities([r['demand_Nm'] for r in transfer],
        [r['demand_Nm']/r['ordinary_yield_Nm'] for r in reference])
    return dict(reference_floors=levels, reference_end_ids=[r['end_id'] for r in reference],
                reference_median=target, transfer_yield_Nm=dict(zip(
                    [r['end_id'] for r in transfer], new)))


def selftest():
    t = [dict(end_id=f't{i}',floor=11,transfer=True,demand_Nm=i+3.) for i in range(4)]
    refs = [dict(end_id=f'r{i}',floor=f,transfer=False,demand_Nm=d,ordinary_yield_Nm=2.)
            for i,(f,d) in enumerate([(10,2.),(10,4.),(12,6.),(12,8.)])]
    got = design(t+refs,11)
    assert got['reference_floors'] == (10,12) and got['reference_median'] == 2.5
    assert got['transfer_yield_Nm']['t0'] == 3./2.5
    assert design(t+refs[:2]+[dict(r,floor=13) for r in refs[2:]],11)['reference_floors'] == (10,13)
    for bad in [t+refs[:2], t+refs+[refs[0]], t[:3]+refs]:
        try:
            design(bad,11)
        except ValueError:
            continue
        raise AssertionError('bad fixture did not fail')
    print('5/5 reference fixtures passed; no time-history solve')


if __name__ == '__main__':
    selftest()
