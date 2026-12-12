#!/usr/bin/env python3
import json, math, re, sys, tarfile
from pathlib import Path


def timing(text):
    parts = re.split(r'(?m)^Time = ([0-9.eE+-]+)\s*$', text)
    rows = []
    for i in range(1, len(parts), 2):
        prev, body = parts[i-1:i+2:2]
        dt = re.findall(r'(?m)^deltaT = ([0-9.eE+-]+)', prev)
        co = re.findall(r'(?m)^Courant Number mean: \S+ max: ([0-9.eE+-]+)', prev)
        clock = re.findall(r'\bClockTime = ([0-9.eE+-]+) s', body)
        if not (dt and co and len(clock) == 1):
            raise ValueError('incomplete step at ' + parts[i])
        rows.append(tuple(map(float, (parts[i], dt[-1], clock[0], co[-1]))))
    assert rows and all(math.isfinite(x) for r in rows for x in r)
    assert all(b[0] > a[0] and b[2] >= a[2] for a,b in zip(rows, rows[1:]))
    sel = [i for i, r in enumerate(rows) if 1 < r[0] <= 2.00000001]
    assert sel and sel[0] > 0 and rows[-1][0] >= 1.99999999
    a, b = rows[sel[0]-1], rows[sel[-1]]
    v = [rows[i][1] for i in sel]
    assert abs(sum(v) - (b[0] - a[0])) < 1e-5
    wall = (b[2] - a[2]) / len(sel)
    dt = sum(v) / len(v)
    assert wall > 0
    return dict(t_start=a[0], t_end=b[0], run_end=rows[-1][0], n_steps=len(sel), mean_deltaT=dt,
                min_deltaT=min(v), max_deltaT=max(v), peak_logged_Co=max(rows[i][3] for i in sel),
                wall_seconds_per_step=wall, wall_window_s=b[2]-a[2],
                core_hours_per_nominal_cycle=48*wall/(3600*.132*dt))


def yplus(path, nz):
    import xml.etree.ElementTree as ET
    piece, = ET.parse(path).getroot().findall('./PolyData/Piece')
    def read(q, typ):
        a, = piece.findall(q)
        assert a.get('format', 'ascii').lower() == 'ascii'
        return list(map(typ, a.text.split()))
    xyz = read('./Points/DataArray', float)
    np = int(piece.get('NumberOfPoints'))
    assert len(xyz) == 3*np
    pts = list(zip(xyz[::3], xyz[1::3], xyz[2::3]))
    nf = int(piece.get('NumberOfPolys'))
    assert nf == 400*nz, (nf,nz)
    ix = read("./Polys/DataArray[@Name='connectivity']", int)
    offsets = read("./Polys/DataArray[@Name='offsets']", int)
    assert offsets == list(range(4, 4*nf+1, 4)) and len(ix) == 4*nf
    assert min(ix) >= 0 and max(ix) < np
    faces = [[pts[i] for i in ix[j:j+4]] for j in range(0, len(ix), 4)]
    yp = read("./CellData/DataArray[@Name='yPlus']", float)
    assert len(yp) == nf
    groups = {k: [] for k in ('all', 'corner', 'midface', 'other')}
    for p,v in zip(faces,yp):
        assert v >= 0 and math.isfinite(v)
        axes = [a for a in (0,1) if all(abs(abs(q[a])-.5)<1e-6 and abs(q[a]-p[0][a])<1e-6 for q in p)]
        assert len(axes) == 1
        a = 1-axes[0]; s = abs(sum(q[a] for q in p)/4)
        area = (max(q[a] for q in p)-min(q[a] for q in p))*(max(q[2] for q in p)-min(q[2] for q in p))
        assert area > 0
        groups['all'].append((v,area))
        groups['corner' if s >= .45 else 'midface' if s <= .25 else 'other'].append((v,area))
    assert abs(sum(a for _,a in groups['all'])-16)<1e-4
    return {k:dict(n_faces=len(v), area=sum(a for _,a in v),
                   area_mean=sum(y*a for y,a in v)/sum(a for _,a in v), maximum=max(y for y,_ in v))
            for k,v in groups.items()}


if __name__ == '__main__':
    cmd, source, *extra = sys.argv[1:]; p = Path(source)
    if cmd == 'yplus':
        obj = yplus(p, int(extra[0]))
    elif cmd == 'timing':
        if p.name.endswith('.tar.gz'):
            with tarfile.open(p) as tf:
                text = tf.extractfile('diagnostics/pimpleFoam.log').read().decode()
        else:
            text = p.read_text()
        obj = timing(text)
    else:
        raise ValueError(cmd)
    print(json.dumps(obj, indent=2, allow_nan=False))
