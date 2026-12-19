"""Private CRC smoke case construction; never copy generated RHS into a prompt."""
from pathlib import Path
from build_cases import make_case, write, foam
from generate_mms import evaluate
import numpy as np

for arm in ('fvmodel', 'direct'):
    case = Path('cases') / arm
    make_case(case, 16, 30, 'ref' if arm == 'fvmodel' else None)
    c = np.load(case/'truth_C.npy', allow_pickle=False)
    d = evaluate(c[:,0], c[:,2])
    u = np.column_stack((d['U'],np.zeros(len(c)),d['W']))
    # Start at the manufactured field; final states must still differ from it.
    for key,value in [('U',u),('k',d['k']),('omega',d['omega']),('nut',d['nut'])]:
        p = case/'0'/key
        s = p.read_text(); prefix,tail = s.split('internalField ',1)
        p.write_text(prefix+'internalField '+foam(value)+';'+tail.split(';',1)[1])
    if arm == 'direct':
        turbulence = case/'constant/momentumTransport'
        turbulence.write_text(turbulence.read_text().replace('kOmegaSST','t11DirectSST'))
        (case/'constant/fvModels').write_text('FoamFile { version 2.0; format ascii; class dictionary; object fvModels; }\n')
        bc = 'boundaryField { left { type zeroGradient; } right { type zeroGradient; } top { type zeroGradient; } bottom { type zeroGradient; } sides { type empty; } }'
        su=np.column_stack((d['Su'],np.zeros(len(c)),d['Sw']))
        for key,v,dim,cl in [('U',su,'0 1 -2 0 0 0 0','volVectorField'),('k',d['Sk'],'0 2 -3 0 0 0 0','volScalarField'),('omega',d['Somega'],'0 0 -2 0 0 0 0','volScalarField')]:
            if not np.isfinite(v).all(): raise ValueError(f'nonfinite RHS {key}')
            write(case,'constant/t11S_'+key,cl,f'dimensions [{dim}];\ninternalField {foam(v)};\n{bc}')
