#!/usr/bin/env python3
"""R50.2 S0-c G0：由 postProcess writeCellCentres 写出的 0/C 取入口面中心，生成 0/U、0/nuTilda 的入口 nonuniform 列表，写 0/ 与驱动所需 json。
用法：g0_inlet.py <case>"""
import sys, re, json, math, pathlib, shutil
import numpy as np
c = pathlib.Path(sys.argv[1]); m = json.loads((c / 'g0_meta.json').read_text())
K = 0.41; Z0, US = m['z0'], m['u_star']
t = (c / '0/C').read_text()
s = t[t.index('boundaryField'):]; s = s[s.index('inlet'):]
mm = re.search(r'value\s+nonuniform\s+List<vector>\s*(\d+)\s*\(', s); n = int(mm.group(1))
rows = re.findall(r'\(([^()]*)\)', s[mm.end():])[:n]; z = np.array([float(r.split()[2]) for r in rows])
i = t.index('internalField'); mi = re.search(r'nonuniform\s+List<vector>\s*(\d+)', t[i:]); ncell = int(mi.group(1))
U = US / K * np.log((z + Z0) / Z0); NT = K * US * (z + Z0)
lu = f'nonuniform List<vector> {n}\n(\n' + '\n'.join(f'({float(u):.12g} 0 0)' for u in U) + '\n)'
ln = f'nonuniform List<scalar> {n}\n(\n' + '\n'.join(f'{float(v):.12g}' for v in NT) + '\n)'
for f in ('U', 'nuTilda', 'p', 'nut'):
    txt = (c / '0.orig' / f).read_text().replace('$INLET_U', lu).replace('$INLET_NT', ln); (c / '0' / f).write_text(txt)
np.save(c / 'n11_g.npy', np.zeros(ncell))
(c / 'n11_case.json').write_text(json.dumps({'kind': 'g0', 'nu': m['nu'], 'cells': ncell}))
(c / 'n11_cfg.json').write_text(json.dumps({'beta': 'none', 'primalMinResTol': 1e-8, 'np': m['np'], 'Jvar': 'nuTilda', 'Jscale': 1.0}))
print('inlet faces', n, 'z range', z.min(), z.max(), 'cells', ncell)
