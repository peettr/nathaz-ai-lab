#!/usr/bin/env python3
"""R50.2 S0-c T2：NASA TMR 2DBFS 四块结构网格（p2dfmt + nmf）→ OpenFOAM polyMesh（展向 1 层，前后 symmetry）。
用法：p2d_to_foam.py <grid.p2dfmt.gz> <grid.nmf> <case_dir> [span=0.1]
约定（由 nmf 范围大小反推，见 S0c 计划）：块维数 (IDIM=2, JDIM, KDIM)；面 1/2 = k=1/k=KDIM（边沿 j），面 5/6 = j=1/j=JDIM（边沿 k），
面 3/4 = 展向 i 面。p2dfmt 每块先 x(j,k) 后 z(j,k)，j 最快。OpenFOAM 坐标：x 流向、y 竖向（= TMR 的 z）、z 展向。
相邻块的重合点按坐标合并（容差 1e-9·H），one-to-one 界面变内部面。"""
import gzip, sys, re, pathlib, collections
import numpy as np

def read_p2d(p):
    tok = gzip.open(p, 'rt').read().split()
    it = iter(tok); nb = int(next(it)); dims = [(int(next(it)), int(next(it))) for _ in range(nb)]
    blocks = []
    for (J, K) in dims:
        n = J * K
        x = np.array([float(next(it)) for _ in range(n)]).reshape(K, J).T   # [j,k]
        z = np.array([float(next(it)) for _ in range(n)]).reshape(K, J).T
        blocks.append((x, z))
    rest = list(it); assert not rest, f'{len(rest)} trailing tokens'
    return blocks

def read_nmf(p):
    ents = []
    for line in pathlib.Path(p).read_text().splitlines():
        m = re.match(r"\s*'([^']+)'\s+(.*?)\\?\s*$", line)
        if m: ents.append((m.group(1), m.group(2).split()))
    return ents

def build(blocks, ents, span):
    # global 2D points with merge
    key = {}; pts = []; pid = []
    tol = 1e-9
    for (x, z) in blocks:
        J, K = x.shape; ids = np.zeros((J, K), int)
        for j in range(J):
            for k in range(K):
                kk = (round(x[j, k] / tol), round(z[j, k] / tol))
                if kk not in key: key[kk] = len(pts); pts.append((x[j, k], z[j, k]))
                ids[j, k] = key[kk]
        pid.append(ids)
    pts = np.array(pts); np2 = len(pts)
    # cells: quad (j,k)-(j+1,k)-(j+1,k+1)-(j,k+1)
    cells = []; cell_of = []
    for b, ids in enumerate(pid):
        J, K = ids.shape; m = np.zeros((J - 1, K - 1), int)
        for j in range(J - 1):
            for k in range(K - 1):
                m[j, k] = len(cells); cells.append((ids[j, k], ids[j + 1, k], ids[j + 1, k + 1], ids[j, k + 1]))
        cell_of.append(m)
    nc = len(cells)
    # check orientation (signed area > 0 in x-y plane); flip if needed
    P = pts
    def area(q): a = P[list(q)]; return 0.5 * np.sum(a[:, 0] * np.roll(a[:, 1], -1) - np.roll(a[:, 0], -1) * a[:, 1])
    A = np.array([area(q) for q in cells]); sgn = np.sign(A)
    assert np.all(sgn == sgn[0]), 'mixed cell orientation'
    if sgn[0] < 0: cells = [(q[0], q[3], q[2], q[1]) for q in cells]
    # boundary edge labels from nmf
    label = {}
    for typ, a in ents:
        if typ == 'one-to-one': continue
        b, f, s1, e1, s2, e2 = (int(v) for v in a[:6]); b -= 1
        if f in (3, 4): continue                       # spanwise faces -> front/back
        ids = pid[b]; J, K = ids.shape
        if f in (1, 2):   # k = 1 / KDIM, edge along j in [s2, e2]
            k = 0 if f == 1 else K - 1; rng = range(s2 - 1, e2 - 1)
            for j in rng: label[frozenset((ids[j, k], ids[j + 1, k]))] = typ
        else:             # f in (5, 6): j = 1 / JDIM, edge along k in [s1, e1]
            j = 0 if f == 5 else J - 1; rng = range(s1 - 1, e1 - 1)
            for k in rng: label[frozenset((ids[j, k], ids[j, k + 1]))] = typ
    # edges -> faces
    edge_cells = collections.defaultdict(list)
    for c, q in enumerate(cells):
        for e in range(4): edge_cells[frozenset((q[e], q[(e + 1) % 4]))].append((c, (q[e], q[(e + 1) % 4])))
    internal = []; bnd = collections.defaultdict(list)
    for ek, lst in edge_cells.items():
        if len(lst) == 2:
            (c0, (a, b)), (c1, _) = lst
            if c0 > c1: c0, c1 = c1, c0; (a, b) = [x for x in lst if x[0] == c0][0][1]
            internal.append((c0, c1, a, b))
        else:
            assert len(lst) == 1, ek
            if ek not in label: raise SystemExit(f'unlabelled boundary edge {sorted(ek)} at {pts[sorted(ek)[0]]}')
            bnd[label[ek]].append((lst[0][0], lst[0][1]))
    # 3D: points layer 0 (z=0) and layer 1 (z=span); quad (a,b) edge face with owner's ccw edge a->b
    # face from 2D edge a->b (ccw around owner): points (a0, b0, b1, a1) -> normal outward from owner
    def eface(a, b): return (a, b, b + np2, a + np2)
    faces = []; owner = []; neigh = []
    internal.sort(key=lambda t: (t[0], t[1]))
    for c0, c1, a, b in internal: faces.append(eface(a, b)); owner.append(c0); neigh.append(c1)
    patches = []
    order = ['viscous_solid', 'farfield_riem', 'back_pressure', 'symmetry_z_strong']
    names = {'viscous_solid': ('walls', 'wall'), 'farfield_riem': ('inlet', 'patch'), 'back_pressure': ('outlet', 'patch'),
             'symmetry_z_strong': ('symUpstream', 'symmetry')}
    for typ in order + sorted(set(bnd) - set(order)):
        if typ not in bnd: continue
        start = len(faces)
        for c, (a, b) in sorted(bnd[typ]): faces.append(eface(a, b)); owner.append(c)
        patches.append((names.get(typ, (typ, 'patch'))[0], names.get(typ, (typ, 'patch'))[1], start, len(faces) - start))
    # front (z=0, normal -z): owner's quad reversed ; back (z=span, normal +z)
    start = len(faces)
    for c, q in enumerate(cells): faces.append((q[0], q[3], q[2], q[1])); owner.append(c)
    patches.append(('front', 'symmetry', start, nc))
    start = len(faces)
    for c, q in enumerate(cells): faces.append(tuple(v + np2 for v in q)); owner.append(c)
    patches.append(('back', 'symmetry', start, nc))
    P3 = np.vstack([np.c_[pts, np.zeros(np2)], np.c_[pts, np.full(np2, span)]])
    return P3, faces, owner, neigh, patches, nc

HDR = 'FoamFile {{ version 2.0; format ascii; class {c}; location "constant/polyMesh"; object {o}; }}\n'
def write(case, P3, faces, owner, neigh, patches, nc):
    d = pathlib.Path(case) / 'constant/polyMesh'; d.mkdir(parents=True, exist_ok=True)
    (d / 'points').write_text(HDR.format(c='vectorField', o='points') + f'{len(P3)}\n(\n' + '\n'.join(f'({x:.15g} {y:.15g} {z:.15g})' for x, y, z in P3) + '\n)\n')
    (d / 'faces').write_text(HDR.format(c='faceList', o='faces') + f'{len(faces)}\n(\n' + '\n'.join('4(' + ' '.join(map(str, f)) + ')' for f in faces) + '\n)\n')
    note = f'note "nPoints:{len(P3)} nCells:{nc} nFaces:{len(faces)} nInternalFaces:{len(neigh)}";'
    (d / 'owner').write_text(HDR.format(c='labelList', o='owner').replace('}\n', f' {note} }}\n', 1) + f'{len(owner)}\n(\n' + '\n'.join(map(str, owner)) + '\n)\n')
    (d / 'neighbour').write_text(HDR.format(c='labelList', o='neighbour').replace('}\n', f' {note} }}\n', 1) + f'{len(neigh)}\n(\n' + '\n'.join(map(str, neigh)) + '\n)\n')
    body = '\n'.join(f'{n}\n{{\n    type {t};\n    nFaces {nf};\n    startFace {s};\n}}' for n, t, s, nf in patches)
    (d / 'boundary').write_text(HDR.format(c='polyBoundaryMesh', o='boundary') + f'{len(patches)}\n(\n{body}\n)\n')
    return {n: nf for n, t, s, nf in patches}

if __name__ == '__main__':
    g, nmf, case = sys.argv[1:4]; span = float(sys.argv[4]) if len(sys.argv) > 4 else 0.1
    blocks = read_p2d(g); ents = read_nmf(nmf)
    out = build(blocks, ents, span); summary = write(case, *out)
    P3 = out[0]
    print({'cells': out[5], 'points': len(P3), 'patches': summary, 'x_range': [float(P3[:, 0].min()), float(P3[:, 0].max())], 'y_range': [float(P3[:, 1].min()), float(P3[:, 1].max())]})
