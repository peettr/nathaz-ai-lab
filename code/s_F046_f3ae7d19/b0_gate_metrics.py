"""B0 pair-level postprocessing, per 分组规则_v1_Lead审定_20261127.md §3.

Input already aligned on the full authorized run window. A zero reference
makes the metric undefined; do not interpolate or silently drop such floors.
Caller must independently verify the 30-geometry × 2-load manifest.
"""
from math import hypot, isfinite


def score_pair(t_os, t_cb, tip_os, tip_cb, drift_os, drift_cb):
    t_os, t_cb = tuple(t_os), tuple(t_cb)
    n = len(t_os)
    if (n < 2 or t_os != t_cb or not all(map(isfinite, t_os))
            or any(b <= a for a, b in zip(t_os, t_os[1:]))):
        raise ValueError('time grids must be finite, strictly increasing, and identical')
    drift_os, drift_cb = tuple(drift_os), tuple(drift_cb)
    if not drift_os or len(drift_os) != len(drift_cb):
        raise ValueError('missing/mismatched floor histories')
    tip_os, tip_cb = tuple(tip_os), tuple(tip_cb)
    drift_os, drift_cb = tuple(map(tuple, drift_os)), tuple(map(tuple, drift_cb))
    for series in (tip_os, tip_cb, *drift_os, *drift_cb):
        if len(series) != n or not all(map(isfinite, series)):
            raise ValueError('incomplete or nonfinite history')
    den = hypot(*tip_os)
    tip = hypot(*(a-b for a, b in zip(tip_os, tip_cb))) / den if den else None
    drifts = []
    for ref, cand in zip(drift_os, drift_cb):
        peak = max(map(abs, ref))
        drifts.append(abs(max(map(abs, cand)) - peak) / peak if peak else None)
    worst = max(drifts) if None not in drifts else None
    known = [tip, *drifts]
    result = (False if any(x is not None and x > .02 for x in known)
              else None if None in known else True)
    return {'tip_nrmse': tip, 'peak_drift_rel_error_by_story': drifts,
            'max_peak_drift_rel_error': worst, 'within_2pct': result}
