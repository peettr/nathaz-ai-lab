"""Assemble full and component-reduced matrices from the paired-model graph."""
from collections import defaultdict
import numpy as np
from scipy.linalg import eigh, solve
from frame_linear_graph import component_terms


def basis(k, m, boundary, cutoff_hz=20.):
    n = len(k)
    b = np.asarray(boundary, dtype=int)
    i = np.setdiff1d(np.arange(n), b)
    psi = np.zeros((n, len(b)))
    psi[b, :] = np.eye(len(b))
    if not len(i):
        return psi, [], False
    kii = k[np.ix_(i, i)]
    psi[i, :] = solve(kii, -k[np.ix_(i, b)], assume_a='pos')
    d = i[m[i] > 0]
    z = i[m[i] == 0]
    if not len(d):
        return psi, [], False
    # Hinge auxiliary rotations have no inertia. Eliminate their force
    # equilibrium exactly for the fixed-interface modal eigenproblem.
    z_from_d = solve(k[np.ix_(z, z)], -k[np.ix_(z, d)], assume_a='pos') if len(z) else np.empty((0, len(d)))
    kd = k[np.ix_(d, d)] + k[np.ix_(d, z)] @ z_from_d
    lam, modes = eigh((kd + kd.T)/2, np.diag(m[d]))
    if min(lam) <= 0:
        raise ValueError('nonpositive fixed-interface eigenvalue')
    hz = np.sqrt(lam)/(2*np.pi)
    picked = np.flatnonzero(hz <= cutoff_hz)
    fallback = not len(picked)
    if fallback:
        picked = np.array([0])
    phi = np.zeros((n, len(picked)))
    phi[d, :] = modes[:, picked]
    phi[z, :] = z_from_d @ phi[d, :]
    return np.column_stack((psi, phi)), hz[picked].tolist(), fallback


def assemble(graph, cutoff_hz=20., physical=()):
    parts = defaultdict(list)
    owners = defaultdict(set)
    for part, keys, k in component_terms(graph):
        parts[part].append((keys, k))
        for key in keys:
            if key is not None:
                owners[key].add(part)
    md = {(node, d): float(m) for node, mass in graph['masses'].items() for d, m in enumerate(mass)}
    if set(md) - set(owners):
        raise ValueError('mass on a DOF missing from the stiffness graph')
    full = sorted(owners)
    full_idx = {d: j for j, d in enumerate(full)}
    assert set(physical) <= set(owners)
    retained = sorted(set(physical) | {d for d, p in owners.items() if len(p) > 1})
    r_idx = {d: j for j, d in enumerate(retained)}
    nf = len(full)
    full_k = np.zeros((nf, nf))
    full_m = np.array([md.get(d, 0.) for d in full])
    blocks = []
    next_col = len(retained)
    metadata = []
    for part, elements in sorted(parts.items()):
        keys = sorted({d for ks, _ in elements for d in ks if d is not None})
        index = {d: j for j, d in enumerate(keys)}
        k = np.zeros((len(keys), len(keys)))
        for keys_e, ke in elements:
            for u, x in enumerate(keys_e):
                for v, y in enumerate(keys_e):
                    if x is not None and y is not None:
                        k[index[x], index[y]] += ke[u, v]
        # Assign each physical nodal mass to a single owning component.
        m = np.array([md.get(d, 0.) if part == min(owners[d]) else 0. for d in keys])
        rows = [full_idx[d] for d in keys]
        full_k[np.ix_(rows, rows)] += k
        b = [d for d in keys if d in r_idx]
        t, freq, fallback = basis(k, m, [index[d] for d in b], cutoff_hz)
        nq = len(freq)
        cols = [r_idx[d] for d in b] + list(range(next_col, next_col+nq))
        next_col += nq
        blocks.append((rows, cols, t))
        metadata.append(dict(part=part, fixed_interface_hz=freq, fallback=fallback, n_interface=len(b)))
    transform = np.zeros((nf, next_col))
    for rows, cols, t in blocks:
        transform[np.ix_(rows, cols)] = t
    if retained and not np.array_equal(transform[[full_idx[d] for d in retained]], np.eye(next_col)[:len(retained)]):
        raise AssertionError('shared interface coordinates were not preserved')
    return dict(dofs=full, K=full_k, M_diag=full_m, T=transform,
                Kr=transform.T @ full_k @ transform,
                Mr=transform.T @ (full_m[:, None]*transform), components=metadata)
