import math


def bisect_yield(evaluate, left, right, rows):
    lo, high_mu = left
    hi, low_mu = right
    if not (0 <= lo < hi and low_mu < 2 <= 4 < high_mu):
        raise ValueError('invalid historical yield bracket')
    for _ in range(10):
        factor = lo + (hi-lo)/2
        try:
            row = evaluate(factor)
        except RuntimeError as exc:
            rows.append({'factor':factor, 'error':str(exc)})
            raise
        row['factor'] = factor
        rows.append(row)
        mu = row['mu_median']
        if not math.isfinite(mu) or not low_mu <= mu <= high_mu:
            raise RuntimeError(f'nonmonotonic or nonfinite median: {mu} outside [{low_mu}, {high_mu}]')
        if 2 <= mu <= 4:
            return factor, row
        if mu > 4:
            lo, high_mu = factor, mu
        else:
            hi, low_mu = factor, mu
    raise RuntimeError('mu gate failed: no median in [2,4] after 10 trials')
