"""Private CRC L-a fixture: retain v2 U, replace SST by constant viscosity."""
import re
import sys
from pathlib import Path
import numpy as np
from build_cases import make_case, foam, write
from generate_mms import primitive

NU_EFF = 0.1
BOUND = 'boundaryField { left { type zeroGradient; } right { type zeroGradient; } top { type zeroGradient; } bottom { type zeroGradient; } sides { type empty; } }'


def replace_once(path, pattern, new):
    result, n = re.subn(pattern, lambda _: new, path.read_text())
    if n != 1:
        raise RuntimeError(f'{path}: expected one match, got {n}')
    path.write_text(result)


def case_la(case, n, steps):
    make_case(case, n, steps)
    cc = np.load(case/'truth_C.npy', allow_pickle=False)
    u, w, _, _ = primitive()(cc[:,0], cc[:,2])
    v = np.column_stack((u[0], np.zeros(len(cc)), w[0]))
    assert np.max(np.abs(u[1]+w[2])) < 1e-12
    assert np.allclose(v, np.load(case/'truth_U.npy',allow_pickle=False), rtol=0, atol=1e-12)
    replace_once(case/'0/U',r'internalField uniform \(2\.8 0 0\);','internalField '+foam(v)+';')
    p = (case/'0/p').read_text()
    assert all(f'{side} {{ type zeroGradient; }}' in p for side in ('left','right','bottom','top'))
    assert 'internalField uniform 0;' in p
    replace_once(case/'constant/momentumTransport',r'simulationType RAS;[^\n]+','simulationType laminar; laminar { model Stokes; }')
    replace_once(case/'constant/physicalProperties',r'1\.5e-5;',f'{NU_EFF};')
    replace_once(case/'constant/fvModels',r'mms \{[^\n]+','')
    replace_once(case/'system/controlDict',rf'writeInterval {steps};',f'writeInterval {steps//2};')
    src = np.column_stack(tuple(u[0]*f[1] + w[0]*f[2] - NU_EFF*(f[3]+f[5]) if f is not None else np.zeros(len(cc)) for f in (u,None,w)))
    assert np.all(np.isfinite(src))
    write(case,'constant/t11S_U','volVectorField','dimensions [0 1 -2 0 0 0 0];\ninternalField '+foam(src)+';\n'+BOUND)
    for field, dims in [('k','0 2 -3 0 0 0 0'),('omega','0 0 -2 0 0 0 0')]:
        write(case,'constant/t11S_'+field,'volScalarField',f'dimensions [{dims}];\ninternalField uniform 0;\n'+BOUND)

if __name__ == '__main__':
    destination = Path(sys.argv[1]); destination.mkdir()
    smoke = sys.argv[2:] == ['smoke']
    for n in ((16,) if smoke else (16,32,64,128)):
        case_la(destination/f'n{n}',n,30 if smoke else 6000)
