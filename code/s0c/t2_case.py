#!/usr/bin/env python3
"""R50.2 S0-c T2：在已转换好的 TMR 后台阶网格上写 system/、constant/、0/（DASimpleFoam + n11_driver.py 用）。
用法：t2_case.py <case> <cfg.json>     cfg: {"coeffs": {...}, "endTime": N, "primalMinResTol": 1e-8}
设置见 S0c_计划_T2与G0.md §A：U∞=1，H=1，ν=1/36000，入口 ν̃=3ν，出口 p=0，symUpstream/front/back symmetry，walls noSlip、ν̃=0。"""
import json, sys, pathlib, re
import numpy as np
HDR = 'FoamFile {{ version 2.0; format ascii; class {c}; location "{l}"; object {o}; }}\n'
NU = 1.0 / 36000.0
def w(p, s): p = pathlib.Path(p); p.parent.mkdir(parents=True, exist_ok=True); p.write_text(s)
case = pathlib.Path(sys.argv[1]); cfg = json.loads(pathlib.Path(sys.argv[2]).read_text())
ncell = int(re.search(r'nCells:(\d+)', (case / 'constant/polyMesh/owner').read_text()[:2000]).group(1))
w(case / 'system/controlDict', HDR.format(c='dictionary', l='system', o='controlDict') +
  f"application DASimpleFoam; startFrom startTime; startTime 0; stopAt endTime; endTime {cfg.get('endTime', 20000)}; deltaT 1;\n"
  f"writeControl timeStep; writeInterval {cfg.get('endTime', 20000)}; purgeWrite 0; writeFormat ascii; writePrecision 12;\n"
  "writeCompression off; timeFormat general; timePrecision 8; runTimeModifiable false;\n")
w(case / 'system/fvSchemes', HDR.format(c='dictionary', l='system', o='fvSchemes') + '''
ddtSchemes {default steadyState;}
gradSchemes {default Gauss linear;}
divSchemes {default none; div(pc) bounded Gauss upwind; div(phi,U) bounded Gauss linearUpwind grad(U);
            div(phi,nuTilda) bounded Gauss upwind; div((nuEff*dev2(T(grad(U))))) Gauss linear;}
laplacianSchemes {default Gauss linear limited corrected 0.5;}
interpolationSchemes {default linear;}
snGradSchemes {default limited corrected 0.5;}
wallDist {method meshWave;}
''')
w(case / 'system/fvSolution', HDR.format(c='dictionary', l='system', o='fvSolution') + '''
solvers { p {solver GAMG; tolerance 1e-12; relTol 0.05; smoother GaussSeidel; maxIter 100;}
  "(U|nuTilda)" {solver smoothSolver; smoother GaussSeidel; tolerance 1e-14; relTol 0.1; maxIter 50;} }
SIMPLE {nNonOrthogonalCorrectors 2; consistent no;}
relaxationFactors {fields {p 0.3;} equations {"(U|nuTilda)" 0.7;}}
''')
w(case / 'system/decomposeParDict', HDR.format(c='dictionary', l='system', o='decomposeParDict') +
  f"numberOfSubdomains {cfg.get('np', 1)};\nmethod scotch;\n")
w(case / 'constant/transportProperties', HDR.format(c='dictionary', l='constant', o='transportProperties') +
  f'transportModel Newtonian;\nnu [0 2 -1 0 0 0 0] {NU!r};\nPr 0.71;\nPrt 0.85;\n')
opts = ''.join(f'  {k} {v};\n' for k, v in cfg.get('coeffs', {}).items())
w(case / 'constant/turbulenceProperties', HDR.format(c='dictionary', l='constant', o='turbulenceProperties') +
  f"simulationType RAS;\nRAS {{\n  RASModel {cfg.get('model', 'SpalartAllmarasR50')};\n  turbulence on;\n  printCoeffs on;\n{opts}}}\n")
sym = '  symUpstream { type symmetry; }\n  front { type symmetry; }\n  back { type symmetry; }\n'
def field(name, cls, dim, internal, walls, inlet, outlet):
    return HDR.format(c=cls, l='0', o=name) + f'dimensions {dim};\ninternalField {internal};\nboundaryField {{\n  walls {{ {walls} }}\n  inlet {{ {inlet} }}\n  outlet {{ {outlet} }}\n{sym}}}\n'
w(case / '0/U', field('U', 'volVectorField', '[0 1 -1 0 0 0 0]', 'uniform (1 0 0)', 'type noSlip;', 'type fixedValue; value uniform (1 0 0);', 'type zeroGradient;'))
w(case / '0/p', field('p', 'volScalarField', '[0 2 -2 0 0 0 0]', 'uniform 0', 'type zeroGradient;', 'type zeroGradient;', 'type fixedValue; value uniform 0;'))
w(case / '0/nuTilda', field('nuTilda', 'volScalarField', '[0 2 -1 0 0 0 0]', f'uniform {3 * NU!r}', 'type fixedValue; value uniform 0;', f'type fixedValue; value uniform {3 * NU!r};', 'type zeroGradient;'))
w(case / '0/nut', field('nut', 'volScalarField', '[0 2 -1 0 0 0 0]', 'uniform 0', 'type calculated; value uniform 0;', 'type calculated; value uniform 0;', 'type calculated; value uniform 0;'))
np.save(case / 'n11_g.npy', np.zeros(ncell))
(case / 'n11_case.json').write_text(json.dumps({'kind': 't2', 'nu': NU, 'cells': ncell}))
(case / 'n11_cfg.json').write_text(json.dumps({'beta': 'none', 'primalMinResTol': cfg.get('primalMinResTol', 1e-8), **cfg}))
print('t2 case written', case, ncell)
