"""Frozen v4.2 environment diagnostics, with supplements 1–3."""

import math

import numpy as np

__all__ = ['column', 'to31', 'surface_pressure', 'field_qc']

_RD = 287.05
_CP = 1005.0
_KAPPA = _RD / _CP
_LV = 2.501e6
_EPS = 0.622
_G = 9.80665
_PTOP = 10000.0
_LEVELS = tuple(h * 100 for h in (
    1000, 975, 950, 925, 900, 850, 800, 750, 700, 650, 600, 550, 500, 450,
    400, 350, 300, 250, 200, 150, 100, 70, 50, 30, 20, 10, 7, 5, 3, 2, 1,
))
_NAMES = ('GHT', 'TT', 'SPECHUMD', 'UU', 'VV')
_OUTPUTS = ('MLCAPE', 'MUCAPE', 'SHEAR06', 'SRH01', 'SRH03', 'SRH01_pos',
            'SRH03_pos', 'BUNK_U', 'BUNK_V')
_NAN = float('nan')


def _vectors(*values):
    a = tuple(np.asarray(v, dtype=np.float64) for v in values)
    if any(v.ndim != 1 or v.shape != a[0].shape for v in a):
        raise ValueError('profiles must be one-dimensional and have equal lengths')
    return a


def _scalar(x):
    a = np.asarray(x, dtype=np.float64)
    if a.ndim != 0:
        raise ValueError('expected a scalar')
    return float(a)


def _pressure_order(p):
    if np.any(p <= 0) or np.any(p[1:] >= p[:-1]):
        raise ValueError('pressure must be positive and strictly decreasing')


def _profile(p, z, t, q, u, v, ps, zs):
    a = _vectors(p, z, t, q, u, v)
    p, z = a[:2]
    if np.isfinite(p).all():
        _pressure_order(p)
    if math.isfinite(ps) and ps <= 30000:
        raise ValueError('finite surface pressure must exceed 300 hPa')
    if not (math.isfinite(ps) and math.isfinite(zs)
            and np.isfinite(p).all() and np.isfinite(z).all()):
        return None, '非有限值'
    keep = (p < ps) & (z > zs)
    if not keep.any():
        return None, '无地上层'
    retained = tuple(x[keep] for x in a)
    if np.any(retained[1][1:] <= retained[1][:-1]):
        return None, '高度不升高'
    return retained, None


def _surface_from_sorted(lp, ght, zs):
    """Vectorized for admitted columns; elevation arrays are (level, column)."""
    j = np.clip(np.count_nonzero(ght <= zs, axis=0) - 1, 0, len(lp) - 2)
    k = np.arange(len(zs))
    lower, upper = ght[j, k], ght[j + 1, k]
    with np.errstate(over='ignore', under='ignore', invalid='ignore'):
        return np.exp(lp[j] + (zs - lower) / (upper - lower) * (lp[j + 1] - lp[j]))


def surface_pressure(p_pa, ght_col, zs):
    """Surface pressure in Pa from a height–log-pressure profile."""
    p, z = _vectors(p_pa, ght_col)
    zs = _scalar(zs)
    if not (math.isfinite(zs) and np.isfinite(p).all() and np.isfinite(z).all()):
        return _NAN
    _pressure_order(p)
    if len(p) < 2 or np.any(z[1:] <= z[:-1]) or zs >= z[-1]:
        return _NAN
    ans = float(_surface_from_sorted(np.log(p), z[:, None], np.array([zs]))[0])
    return ans if math.isfinite(ans) and ans > 0 else _NAN


def to31(p_pa, z_m, t_k, q_kgkg, u, v, ps_pa, zs_m):
    """Interpolate a sounding to admitted common pressure levels."""
    ps, zs = _scalar(ps_pa), _scalar(zs_m)
    a, reason = _profile(p_pa, z_m, t_k, q_kgkg, u, v, ps, zs)
    if reason:
        return tuple(np.empty(0, dtype=np.float64) for _ in range(6))
    p, z, t, q, u, v = a
    data = np.stack((z, t, q, u, v), axis=1)
    ok = np.isfinite(data).all(axis=1) & (q >= 0) & (q < 1)
    lp = np.log(p)
    rows = []
    for target in _LEVELS:
        j = int(np.searchsorted(-p, -target))
        if j == len(p):
            break
        if p[j] == target:
            if ok[j]:
                rows.append((target, *data[j]))
        elif j and ok[j-1] and ok[j]:
            fraction = (math.log(target) - lp[j-1]) / (lp[j] - lp[j-1])
            lo, hi = data[j-1:j+1].copy()
            lo[2] /= 1 - lo[2]
            hi[2] /= 1 - hi[2]
            row = lo + fraction * (hi - lo)
            row[2] /= 1 + row[2]
            rows.append((target, *row))
    out = np.asarray(rows, dtype=np.float64).reshape(-1, 6)
    return tuple(out[:, j].copy() for j in range(6))


def _cut_at(condition):
    hits = np.flatnonzero(condition)
    return int(hits[0]) + 1 if len(hits) else len(condition)


def _rs(p, t):
    es = 611.2 * math.exp(17.67 * (t - 273.15) / (t - 29.65))
    if es >= p or t <= 29.65:
        raise ValueError('outside saturation formula domain')
    return _EPS * es / (p - es)


def _lcl(p0, t0, r0):
    """Return (log pressure, temperature), or None at/beyond the cap."""
    if r0 == 0 or p0 <= _PTOP:
        return None
    hi, lo = math.log(p0), math.log(_PTOP)
    base = hi

    def dry(x):
        return t0 * math.exp(_KAPPA * (x - base))

    if _rs(p0, t0) <= r0:
        return hi, t0
    if _rs(_PTOP, dry(lo)) >= r0:
        return None
    while hi - lo > 1e-10:
        mid = 0.5 * (hi + lo)
        if _rs(math.exp(mid), dry(mid)) > r0:
            hi = mid
        else:
            lo = mid
    x = 0.5 * (hi + lo)
    return x, dry(x)


def _moist_rhs(x, t):
    r = _rs(math.exp(x), t)
    return (_RD*t + _LV*r) / (_CP + _LV**2*r*_EPS/(_RD*t*t))


def _cape(parcel, lp, t_env, r_env):
    lcl = _lcl(*parcel)
    if lcl is None:
        return 0.0, True
    start, t = lcl
    top = math.log(_PTOP)
    stops = [start, *lp[(lp < start) & (lp > top)], top]
    grid = np.concatenate([
        np.linspace(a, b, max(1, math.ceil((a-b)/5e-4)) + 1)[:-1]
        for a, b in zip(stops, stops[1:])
    ] + [np.array([top])])
    te = np.interp(grid, lp[::-1], t_env[::-1])
    re = np.interp(grid, lp[::-1], r_env[::-1])
    tv_env = te * (1 + .608*re)
    prev = max(0.0, t * (1 + .608*_rs(math.exp(start), t)) - tv_env[0])
    area = 0.0
    for i, (x, y) in enumerate(zip(grid, grid[1:]), 1):
        h = y-x
        mid = x + .5*h
        k1 = _moist_rhs(x, t)
        k2 = _moist_rhs(mid, t + .5*h*k1)
        k3 = _moist_rhs(mid, t + .5*h*k2)
        k4 = _moist_rhs(y, t + h*k3)
        t += h*(k1 + 2*k2 + 2*k3 + k4)/6
        curr = max(0.0, t * (1 + .608*_rs(math.exp(y), t)) - tv_env[i])
        area += -.5*h*(prev + curr)
        prev = curr
    return float(_RD*area), False


def _ml(p, t, r, top):
    p0 = p[0]
    j = _cut_at(p <= top)
    # Form theta at data levels, then interpolate theta and r in pressure.
    theta = t[:j] * (1e5 / p[:j])**_KAPPA
    mix = r[:j]
    pp = np.r_[p[:j-1], top]
    th = np.r_[theta[:-1], np.interp(top, p[:j][::-1], theta[::-1])]
    rr = np.r_[mix[:-1], np.interp(top, p[:j][::-1], mix[::-1])]
    weights = (pp[:-1] - pp[1:]) / (2*(p0-top))
    return float(p0), float(weights @ (th[:-1]+th[1:])*(p0/1e5)**_KAPPA), float(weights @ (rr[:-1]+rr[1:]))


def _mu(p, t, r, bottom):
    available = np.flatnonzero(p >= bottom)
    if not len(available):
        return None
    pp, tt, rr = (x[available] for x in (p, t, r))
    theta_e = tt * (1e5/pp)**(.2854*(1-.28*rr))
    wet = rr > 0
    if wet.any():
        rw, tw, pw = rr[wet], tt[wet], pp[wet]
        ep = pw * (rw / (_EPS+rw))
        tl = 2840 / (3.5*np.log(tw)-np.log(ep/100)-4.805) + 55
        theta_e[wet] *= np.exp((3.376/tl-.00254)*1e3*rw*(1+.81*rw))
    i = int(available[np.argmax(theta_e)])
    return float(p[i]), float(t[i]), float(r[i])


def _thermo(out, p, t, q, ps):
    j = _cut_at(p <= _PTOP)
    p, t, q = p[:j], t[:j], q[:j]
    if (not np.isfinite(t).all() or not np.isfinite(q).all()
            or np.any(t <= 0) or np.any((q < 0) | (q >= 1))):
        return '非有限值'
    ml_top = ps - 10000
    ml_missing = p[0] <= ml_top or p[-1] > ml_top
    if p[-1] > _PTOP:
        return 'ML层不足' if ml_missing else '顶不到100hPa'
    r = q / (1-q)
    lp = np.log(p)
    parcels = (('MLCAPE', None if ml_missing else _ml(p, t, r, ml_top)),
               ('MUCAPE', _mu(p, t, r, ps - 30000)))
    for name, parcel in parcels:
        if parcel is not None:
            cap, capped_lcl = _cape(parcel, lp, t, r)
            out[name] = cap
            if capped_lcl:
                out['status']['cape0'].append(name)
    return 'ML层不足' if ml_missing else None


def _wind(out, z, u, v, zs, u10, v10, storm):
    keep = z > zs + 10.0
    z, u, v = z[keep], u[keep], v[keep]
    j = _cut_at(z >= zs + 6000.0)
    z, u, v = z[:j], u[:j], v[:j]
    if not (math.isfinite(u10) and math.isfinite(v10)
            and np.isfinite(u).all() and np.isfinite(v).all()):
        return '非有限值'
    if not len(z) or z[-1] < zs + 6000.0:
        return '顶不到6km'
    h = np.r_[0., 10., z-zs]
    u, v = np.r_[u10, u10, u], np.r_[v10, v10, v]

    def wind_at(height):
        return np.column_stack((np.interp(height, h, u), np.interp(height, h, v)))

    w6 = wind_at([6000.0])[0]
    out['SHEAR06'] = math.hypot(*(w6 - [u10, v10]))
    if storm is None:
        w = wind_at(np.arange(13, dtype=np.float64) * 500.)
        du, dv = (w[-1] + w[-2] - w[0] - w[1]) * .5
        speed = math.hypot(du, dv)
        if speed < 1e-6:
            return '剪切为零'
        storm = w.mean(axis=0) + (7.5/speed)*np.array([dv, -du])
    out['BUNK_U'], out['BUNK_V'] = map(float, storm)
    for name, top in (('SRH01', 1000.), ('SRH03', 3000.)):
        rel = wind_at(np.r_[h[h < top], top]) - storm
        du, dv = np.diff(rel, axis=0).T
        seg = rel[:-1, 1]*du - rel[:-1, 0]*dv
        out[name] = float(seg.sum())
        out[name+'_pos'] = float(np.maximum(seg, 0).sum())
    return None


def column(p_pa, z_m, t_k, q_kgkg, u, v, ps_pa, zs_m, u10, v10, storm=None):
    """Calculate independent thermodynamic and kinematic column diagnostics."""
    ps, zs = _scalar(ps_pa), _scalar(zs_m)
    if storm is not None:
        storm = np.asarray(storm, dtype=np.float64)
        if storm.shape != (2,) or not np.isfinite(storm).all():
            raise ValueError('storm must have exactly two finite components')
    a, reason = _profile(p_pa, z_m, t_k, q_kgkg, u, v, ps, zs)
    out = dict.fromkeys(_OUTPUTS, _NAN)
    status = out['status'] = dict(thermo='ok', wind='ok', cape0=[])
    if reason:
        status['thermo'] = status['wind'] = '删失:'+reason
        return out
    p, z, t, q, u, v = a
    try:
        thermal = _thermo(out, p, t, q, ps)
    except (ArithmeticError, ValueError):
        # Formula domain failure for nonphysical profiles not covered by the card.
        out['MLCAPE'] = out['MUCAPE'] = _NAN
        status['cape0'].clear()
        thermal = '非有限值'
    wind = _wind(out, z, u, v, zs, _scalar(u10), _scalar(v10), storm)
    if thermal:
        status['thermo'] = '删失:'+thermal
    if wind:
        status['wind'] = '删失:'+wind
    return out


def _negative_covariance(x, y):
    # Pearson correlation has the sign of the centered dot product when defined.
    scale_x, scale_y = np.max(np.abs(x)), np.max(np.abs(y))
    if scale_x == 0 or scale_y == 0:
        return False
    x, y = x/scale_x, y/scale_y
    return bool((x-x.mean()) @ (y-y.mean()) < 0)


def field_qc(fields, mask):
    """Return triggered field rules and the union of cell violations ②–④."""
    mask = np.asarray(mask, dtype=bool)
    if mask.ndim != 2:
        raise ValueError('mask must be two-dimensional')
    n = int(mask.sum())
    bad_cells = np.zeros_like(mask)
    packed = {}
    for key, value in fields.items():
        value = np.asarray(value)
        if value.shape != mask.shape:
            raise ValueError('field shape must match mask')
        packed[key] = np.asarray(value[mask], dtype=np.float64)
    try:
        z, t, q, u, v = [np.stack([packed[name, p] for p in _LEVELS]) for name in _NAMES]
        zs, u10, v10 = (packed[name, 200100] for name in ('SOILHGT', 'UU', 'VV'))
    except KeyError as exc:
        raise ValueError(f'missing required field {exc.args[0]}') from exc
    errors = {}
    if any(not np.isfinite(val).all() for val in packed.values()):
        errors[1] = '①非有限值'
    if n == 0:
        return [], bad_cells
    pressure = np.asarray(_LEVELS, dtype=np.float64)
    lp = np.log(pressure)
    finite_z = np.isfinite(z).all(axis=0)
    bad3 = (finite_z & (z[1:] <= z[:-1]).any(axis=0)) | (zs >= z[-1])
    usable = finite_z & np.isfinite(zs) & ~bad3
    ps = np.full(n, _NAN, dtype=np.float64)
    ps[usable] = _surface_from_sorted(lp, z[:, usable], zs[usable])
    above = usable & (pressure[:, None] < ps) & (z > zs)
    out_of_range = ((t < 150) | (t > 350) | (q < 0) | (q > .04)
                    | (np.abs(u) > 150) | (np.abs(v) > 150))
    bad2 = (above & out_of_range).any(axis=0) | (usable & ((np.abs(u10)>150) | (np.abs(v10)>150)))
    pair = above[:-1] & above[1:] & (pressure[1:, None] >= _PTOP)
    k, j = np.nonzero(pair)
    with np.errstate(over='ignore', invalid='ignore', divide='ignore'):
        tv_lower = t[k,j]*(1+.608*q[k,j]/(1-q[k,j]))
        tv_upper = t[k+1,j]*(1+.608*q[k+1,j]/(1-q[k+1,j]))
        static = (_RD/_G) * ((tv_lower+tv_upper)*.5) * (lp[k]-lp[k+1])
        relative = np.abs((z[k+1,j]-z[k,j])-static)/static
    bad4 = np.zeros(n, dtype=bool)
    bad4[j[(relative > .05) & np.isfinite(static) & (static > 0)]] = True
    for rule, bad, msg in ((2,bad2,'②超出范围'), (3,bad3,'③高度剖面不合格'),
                           (4,bad4,'④静力厚度不符')):
        count = int(bad.sum())
        if 200*count > n:
            errors[rule] = f'{msg} ({count}/{n})'
    bad_cells[mask] = bad2 | bad3 | bad4
    for i, p in enumerate(pressure):
        cells = above[i]
        if cells.sum() >= 30:
            vals = [a[i,cells] for a in (z,t,u,v)]
            humid = q[i,cells]
            is_constant = any(np.isfinite(a).all() and np.max(a) == np.min(a) for a in vals)
            if 30000 <= p <= 100000 and np.isfinite(humid).all():
                is_constant |= bool(np.max(humid) == np.min(humid) or np.max(humid) < 1e-5)
            if is_constant:
                errors.setdefault(5, f'⑤常值或过干层 ({int(p)} Pa)')
        if 30000 <= p <= 97500 and 0 < i < len(pressure)-1:
            cells = above[i-1] & above[i] & above[i+1]
            if cells.sum() >= 30:
                for a in (u, v):
                    lo, mid, hi = a[i-1:i+2,cells]
                    if (np.isfinite([lo,mid,hi]).all() and _negative_covariance(mid,lo)
                            and _negative_covariance(mid,hi)):
                        errors.setdefault(6, f'⑥与上下邻层均负相关 ({int(p)} Pa)')
    return [errors[k] for k in sorted(errors)], bad_cells
