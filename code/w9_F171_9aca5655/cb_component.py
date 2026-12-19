"""Component-level Craig–Bampton basis; no global frame or run driver."""
import numpy as np
from scipy.linalg import eigh, solve


def component_basis(stiffness, mass, interface):
    """Return T and eigenfrequencies for a locally assembled component.

    Inputs must already have supports and kinematic constraints eliminated.
    DOFs shared between components must be in `interface`; the assembler
    must sum elemental/component contributions, not slice global matrices.
    The frozen fallback retains the first mode if no mode is <=20 Hz.
    """
    k, m = (np.asarray(a, dtype=float) for a in (stiffness, mass))
    n = k.shape[0]
    if k.shape != (n,n) or m.shape != (n,n):
        raise ValueError('bad component matrix dimensions')
    if any(not np.isfinite(a).all() or not np.allclose(a, a.T) for a in (k,m)):
        raise ValueError('inconsistent component matrices')
    b = np.asarray(tuple(interface), dtype=int)
    if len(set(b)) != len(b) or any(j < 0 or j >= n for j in b):
        raise ValueError('invalid interface indices')
    i = np.setdiff1d(np.arange(n), b)
    if not i.size:
        return np.eye(n)[:, b], np.empty(0), False
    kii, mii = (a[np.ix_(i,i)] for a in (k,m))
    w2, v = eigh(kii, mii)
    if np.any(w2 <= 0):
        raise ValueError('nonpositive fixed-interface mode')
    freq = np.sqrt(w2) / (2 * np.pi)
    take = np.flatnonzero(freq <= 20.0)
    fallback = not take.size
    if fallback:
        take = np.array([0])
    psi = solve(kii, -k[np.ix_(i,b)], assume_a='pos') if b.size else np.empty((i.size,0))
    t = np.zeros((n, b.size + take.size))
    t[b,:b.size] = np.eye(b.size)
    t[i,:b.size] = psi
    t[i,b.size:] = v[:,take]
    return t, freq[take], fallback
