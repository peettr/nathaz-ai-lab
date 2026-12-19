"""Low generalized modes via reciprocal spectrum; preserve the original K and M."""
import numpy as np
from scipy.linalg import eigh


def modes(k, m):
    k, m = np.asarray(k), np.asarray(m)
    if k.shape != (len(m), len(m)) or np.any(m < 0) or np.count_nonzero(m) < 3:
        raise ValueError('invalid modal matrix shape or mass')
    if not np.allclose(k, k.T, rtol=1e-12, atol=1e-8):
        raise ValueError('nonsymmetric modal stiffness')
    # M is positive semidefinite; K is SPD after support constraints.
    # Invert the three largest positive eigenvalues of M v = eta K v.
    # Massless coordinates correspond to eta=0, not low finite frequencies.
    eta = eigh(np.diag(m), (k+k.T)/2, subset_by_index=[len(m)-3,len(m)-1], eigvals_only=True)
    if not np.all(np.isfinite(eta) & (eta>0)):
        raise ValueError('nonpositive reciprocal mode')
    return 1/eta[::-1]
