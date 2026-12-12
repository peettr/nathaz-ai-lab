"""Deterministic bracket search over positive yield coefficients."""
import math


def search(history, evaluate, record, limit=10, *, weak_factors=()):
    pts = sorted((float(f), float(m)) for f, m in history
                 if math.isfinite(f) and f > 0 and math.isfinite(m))
    weak = [float(f) for f in weak_factors]
    if any(not math.isfinite(f) or f<=0 for f in weak):
        raise ValueError('invalid censored weak coefficient')
    if not pts and not weak:
        raise ValueError('no valid historical trials')
    if any(2 <= m <= 4 for _, m in pts):
        raise RuntimeError('historical data already in target; check input selection')
    high = [f for f, m in pts if m > 4.] + weak
    low = [f for f, m in pts if m < 2.]
    if high and low:
        pairs = [(b-a, a, b) for a in high for b in low if a < b]
        if not pairs:
            raise RuntimeError('no ordered bracket: inconsistent monotonic direction')
        _, a, b = min(pairs)
    else:
        a, b = (max(high) if high else None), (min(low) if low else None)
    for i in range(1, limit + 1):
        if a is not None and b is not None:
            f, mode = a + (b-a)/2., 'bisect'
        elif a is not None:
            f, mode = 2.*a, 'expand_up'
        else:
            f, mode = .5*b, 'expand_down'
        if f in weak or any(f == x for x, _ in pts):
            raise RuntimeError('numerically exhausted bracket')
        try:
            row = evaluate(1., f)
        except RuntimeError as exc:
            record('trial_error', attempt=i, factor=f, bracket=[a,b], mode=mode, error=str(exc))
            raise RuntimeError('invalid midpoint/expansion; no assumed bracket update') from exc
        if row.get('over_upper'):
            if row['mu_median'] is not None:
                raise ValueError('censored endpoint cannot carry a median')
            record('cal_trial', attempt=i, bracket=[a,b], mode=mode, monotonic_violations=None, **row)
            weak.append(f)
            a=f
            continue
        m = row['mu_median']
        comparable = [(x, y) for x, y in pts if (a is None or x >= a) and (b is None or x <= b)]
        violations = [(x,y) for x,y in comparable if (x-f)*(y-m) > 0 and not math.isclose(y,m,rel_tol=1e-8,abs_tol=1e-10)]
        record('cal_trial', attempt=i, bracket=[a,b], mode=mode, monotonic_violations=violations, **row)
        if 2 <= m <= 4:
            return row
        if not math.isfinite(m):
            raise RuntimeError('nonfinite median; bracket unchanged')
        if m > 4:
            a = f
        else:
            b = f
        pts.append((f,m))
    raise RuntimeError('mid-band yield gate not reached within 10 trials')
