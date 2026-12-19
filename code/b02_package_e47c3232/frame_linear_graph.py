"""Candidate paired-model graph: OpenSees and CB share one element inventory.
No solver execution at import. Calibration, CB assembly and time integration
are deliberately separate; this module alone is not a submission driver.
"""
from collections import defaultdict
import math

E = 206e9
HINGE_K = 2e10


def build(g, section_scale):
    if not math.isfinite(section_scale) or section_scale <= 0:
        raise ValueError('nonpositive section scale')
    joints = {n['id']: (j, n) for j, n in enumerate(g['nodes'], 1)}
    if len(joints) != len(g['nodes']):
        raise ValueError('duplicate node')
    xy = {j: (n['x_m'], n['y_m']) for j, n in joints.values()}
    fixed = {j for j, n in joints.values() if n['fixed']}
    aliases = {}
    members = []
    masses = {}
    levels = defaultdict(list)
    for j, n in joints.values():
        if j not in fixed:
            levels[n['floor']].append((j, n))
    weights = {}
    for k, nodes in levels.items():
        width = g.get('floor_width_m', {}).get(k, g['floor_bays'][k] * g['bay_width_m'])
        w = g.get('floor_mass_weights', {}).get(k, {n['id']: 1/len(nodes) for j, n in nodes})
        if set(w) != {n['id'] for _, n in nodes} or not math.isclose(sum(w.values()), 1):
            raise ValueError(f'bad floor load/mass weights: {k}')
        for j, n in nodes:
            weights[j] = w[n['id']]
            m = 1000 * 6 * width * w[n['id']]
            masses[j] = (m, m, 1e-8)
    group = {k: index for index, floors in enumerate(g['substructures_floor_groups']) for k in floors}
    if set(group) != set(levels):
        raise ValueError('partition does not cover floors')

    def hinge(master, component):
        tag = len(xy) + 1
        xy[tag] = xy[master]
        aliases[(tag, 0)] = (master, 0)
        aliases[(tag, 1)] = (master, 1)
        members.append(('hinge', master, tag, HINGE_K, 0., component))
        return tag

    for e in g['elements']:
        i, ni = joints[e['i']]
        j, nj = joints[e['j']]
        c = group[max(ni['floor'], nj['floor'])]
        if e['kind'] == 'beam':
            i, j = hinge(i, c), hinge(j, c)
            area, inertia = .024, .00040
        elif e['kind'] == 'column':
            if i in fixed:
                i = hinge(i, c)
            area, inertia = .03, .00055
        else:
            raise ValueError(f'unknown member kind: {e["kind"]}')
        if math.dist(xy[i], xy[j]) <= 0:
            raise ValueError(f'zero length frame member: {e["id"]}')
        members.append(('beam', i, j, area * section_scale, inertia * section_scale * e['soft_scale'], c))
    return dict(xy=xy, fixed=fixed, aliases=aliases, members=members,
                masses=masses, floors=dict(levels), weights=weights, group=group)


def create_opensees(ops, graph, explicit_fixed_aux=False):
    ops.wipe()
    ops.model('basic', '-ndm', 2, '-ndf', 3)
    ops.geomTransf('Linear', 1)
    ops.uniaxialMaterial('Elastic', 1, HINGE_K)
    for tag, xy in graph['xy'].items():
        ops.node(tag, *xy)
        if tag in graph['fixed']:
            ops.fix(tag, 1, 1, 1)
    for tag, mass in graph['masses'].items():
        ops.mass(tag, *mass)
    for (aux, dof), (master, _) in graph['aliases'].items():
        if dof == 0:
            if explicit_fixed_aux and master in graph["fixed"]:
                ops.fix(aux, 1, 1, 0)
            else:
                ops.equalDOF(master, aux, 1, 2)
    for eid, (kind, i, j, a, inertia, _) in enumerate(graph['members'], 1):
        if kind == 'hinge':
            ops.element('zeroLength', eid, i, j, '-mat', 1, '-dir', 3)
        else:
            ops.element('elasticBeamColumn', eid, i, j, a, E, inertia, 1)


def component_terms(graph):
    """Yield (partition, unconstrained DOF keys, elemental stiffness).

    Resolve the same equalDOF map used by OpenSees; None denotes a fixed DOF.
    Repeated keys are intentional and must be added, not assigned.
    """
    import numpy as np

    def key(tag, d):
        q = graph['aliases'].get((tag, d), (tag, d))
        return None if q[0] in graph['fixed'] else q

    for kind, i, j, a, inertia, component in graph['members']:
        if kind == 'hinge':
            yield component, [key(i, 2), key(j, 2)], a * np.array([[1., -1.], [-1., 1.]])
            continue
        dx, dy = (graph['xy'][j][k] - graph['xy'][i][k] for k in (0, 1))
        le = math.hypot(dx, dy)
        c, s = dx/le, dy/le
        rot = np.array([[c, s, 0.], [-s, c, 0.], [0., 0., 1.]])
        t = np.zeros((6, 6))
        t[:3, :3] = t[3:, 3:] = rot
        k = np.zeros((6, 6))
        k[np.ix_([0, 3], [0, 3])] = E*a/le*np.array([[1., -1.], [-1., 1.]])
        ids = [1, 2, 4, 5]
        k[np.ix_(ids, ids)] = E*inertia/le**3 * np.array([
            [12., 6*le, -12., 6*le], [6*le, 4*le**2, -6*le, 2*le**2],
            [-12., -6*le, 12., -6*le], [6*le, 2*le**2, -6*le, 4*le**2]])
        yield component, [key(tag, d) for tag in (i, j) for d in range(3)], t.T @ k @ t
