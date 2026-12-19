#!/usr/bin/env python3
"""R50.2 S0-b N11：生成检验算例（OpenFOAM 文本文件）。不跑任何求解器。
用法：
  n11_make_case.py mesh <case> box|channel <N>          写 system/、constant/（含 blockMeshDict），等作业跑 blockMesh
  n11_make_case.py fields <case> <field-kind> <cfg.json> 读 <case>/C（writeCellCentres 输出）写 0/ 与 turbulenceProperties
box：x∈[0.5,1.5]，y∈[−0.5,0.5]，z∈[0,0.02]，N×N×1，二维（front/back empty），底边 wall，其余 patch。
channel：x∈[0,10]，y∈[0,1]，4N×N×1，入口 U=(1,0,0)，出口 p=0，上下壁面，ν=1e-4。
field-kind（box）：mix | shear | strain | rot | vortex05 | vortexm15（u_θ = r^n）；channel：flow。
"""
import json, sys, math, pathlib
import numpy as np

HDR = 'FoamFile {{ version 2.0; format ascii; class {cls}; location "{loc}"; object {obj}; }}\n'
NU = 1.0e-4
def nuK(kind): return 1.0e-5 if kind in ('rchannel', 'pchannel') else NU

def w(p, s):
    p = pathlib.Path(p); p.parent.mkdir(parents=True, exist_ok=True); p.write_text(s)

def mesh(case, kind, N):
    c = pathlib.Path(case)
    if kind == 'box':
        x0, x1, y0, y1, nx, ny = 0.5, 1.5, -0.5, 0.5, N, N
        patches = ('bottom wall', 'top patch', 'left patch', 'right patch')
    elif kind == 'channel':
        x0, x1, y0, y1, nx, ny = 0.0, 10.0, 0.0, 1.0, 4 * N, N
        patches = ('bottom wall', 'top wall', 'left patch', 'right patch')
    elif kind == 'pchannel':  # periodic, fully developed channel (cyclic in x, meanVelocityForce), 2 cells in x
        x0, x1, y0, y1, nx, ny = 0.0, 0.1, 0.0, 1.0, 2, N
        patches = ('bottom wall', 'top wall', 'left cyclic', 'right cyclic')
    else:  # rchannel: long channel for the fully-rough log-law check
        x0, x1, y0, y1, nx, ny = 0.0, 40.0, 0.0, 1.0, 10 * N, N
        patches = ('bottom wall', 'top wall', 'left patch', 'right patch')
    z0, z1 = 0.0, 0.02
    grade = '1' if kind == 'box' else '((0.5 0.5 4) (0.5 0.5 0.25))'
    bm = HDR.format(cls='dictionary', loc='system', obj='blockMeshDict') + f'''
convertToMeters 1;
vertices ( ({x0} {y0} {z0}) ({x1} {y0} {z0}) ({x1} {y1} {z0}) ({x0} {y1} {z0})
           ({x0} {y0} {z1}) ({x1} {y0} {z1}) ({x1} {y1} {z1}) ({x0} {y1} {z1}) );
blocks ( hex (0 1 2 3 4 5 6 7) ({nx} {ny} 2) simpleGrading (1 {grade} 1) );
boundary (
  bottom {{ type {patches[0].split()[1]}; faces ((0 1 5 4)); }}
  top    {{ type {patches[1].split()[1]}; faces ((3 7 6 2)); }}
  left   {{ type {patches[2].split()[1]};{' neighbourPatch right;' if kind == 'pchannel' else ''} faces ((0 4 7 3)); }}
  right  {{ type {patches[3].split()[1]};{' neighbourPatch left;' if kind == 'pchannel' else ''} faces ((1 2 6 5)); }}
  frontAndBack {{ type symmetry; faces ((0 3 2 1) (4 5 6 7)); }}
);
'''
    w(c / 'system/blockMeshDict', bm)
    w(c / 'system/controlDict', HDR.format(cls='dictionary', loc='system', obj='controlDict') + '''
application DASimpleFoam; startFrom startTime; startTime 0; stopAt endTime; endTime 1; deltaT 1;
writeControl timeStep; writeInterval 1; purgeWrite 0; writeFormat ascii; writePrecision 17;
writeCompression off; timeFormat general; timePrecision 8; runTimeModifiable false;
''')
    w(c / 'system/fvSchemes', HDR.format(cls='dictionary', loc='system', obj='fvSchemes') + '''
ddtSchemes {default steadyState;}
gradSchemes {default Gauss linear;}
divSchemes {default none; div(pc) bounded Gauss upwind; div(phi,U) bounded Gauss linearUpwind grad(U);
            div(phi,nuTilda) bounded Gauss upwind; div((nuEff*dev2(T(grad(U))))) Gauss linear;}
laplacianSchemes {default Gauss linear corrected;}
interpolationSchemes {default linear;}
snGradSchemes {default corrected;}
wallDist {method meshWave;}
''')
    w(c / 'system/fvSolution', HDR.format(cls='dictionary', loc='system', obj='fvSolution') + '''
solvers { p {solver GAMG; tolerance 1e-12; relTol 0.1; smoother GaussSeidel; maxIter 50;}
  "(U|nuTilda)" {solver smoothSolver; smoother GaussSeidel; tolerance 1e-14; relTol 0.1; maxIter 50;} }
SIMPLE {nNonOrthogonalCorrectors 0; consistent no; pRefCell 0; pRefValue 0;}
relaxationFactors {fields {p 0.3;} equations {"(U|nuTilda)" 0.7;}}
''')
    w(c / 'constant/transportProperties', HDR.format(cls='dictionary', loc='constant', obj='transportProperties') +
      f'transportModel Newtonian;\nnu [0 2 -1 0 0 0 0] {nuK(kind)};\nPr 0.71;\nPrt 0.85;\n')
    (c / '0').mkdir(exist_ok=True)
    (c / 'n11_case.json').write_text(json.dumps({'kind': kind, 'N': N, 'nu': nuK(kind)}))

def read_C(case):
    t = (pathlib.Path(case) / 'C').read_text()
    i = t.index('internalField'); j = t.index('(', i); n = int(t[i:j].split()[-1])
    body = t[j + 1:]; rows = []
    for line in body.splitlines():
        line = line.strip()
        if line.startswith('(') and line.endswith(')'):
            rows.append([float(v) for v in line[1:-1].split()])
            if len(rows) == n: break
    a = np.array(rows); assert a.shape == (n, 3); return a

def vlist(a):
    return f'nonuniform List<vector> {len(a)}\n(\n' + '\n'.join(f'({x:.17g} {y:.17g} {z:.17g})' for x, y, z in a) + '\n)'

def slist(a):
    return f'nonuniform List<scalar> {len(a)}\n(\n' + '\n'.join(f'{v:.17g}' for v in a) + '\n)'

def ufield(kind, X):
    x, y = X[:, 0], X[:, 1]; z = np.zeros_like(x)
    if kind == 'shear': return np.c_[2.0 * y, z, z]
    if kind == 'strain': return np.c_[0.5 * x, -0.5 * y, z]
    if kind == 'rot': return np.c_[-1.5 * y, 1.5 * x, z]
    if kind.startswith('vortex'):
        n = {'vortex05': 0.5, 'vortexm15': -1.5}[kind]; r = np.hypot(x, y); ut = r ** n
        return np.c_[-ut * y / r, ut * x / r, z]
    if kind == 'mix':
        r = np.hypot(x, y); ut = r ** 0.5
        return np.c_[-ut * y / r + 0.3 * y + 0.2 * x, ut * x / r - 0.2 * y + 0.1 * np.sin(3 * x), z]
    raise SystemExit(kind)

def fields(case, kind, cfg):
    c = pathlib.Path(case); X = read_C(c); info = json.loads((c / 'n11_case.json').read_text())
    x, y = X[:, 0], X[:, 1]
    if info['kind'] == 'box':
        U = ufield(kind, X)
        nuT = NU * 10.0 ** (5.0 * (y + 0.5) - 2.0) * (1.0 + 0.5 * np.sin(3 * x))   # χ ≈ 0.005–1500
        g = 0.6 * np.sin(2 * math.pi * x) * np.cos(math.pi * y)
        uBC = {'bottom': 'zeroGradient', 'top': 'zeroGradient', 'left': 'zeroGradient', 'right': 'zeroGradient'}
        pBC = {'right': 'fixedValue'}
    else:
        nu = info['nu']; U = np.c_[np.ones_like(x), 0 * x, 0 * x]; nuT = 3 * nu * np.ones_like(x); g = np.zeros_like(x)
        pBC = {'right': 'fixedValue'}
    def bc(name, patchspec):
        return '\n'.join(f'  {p} {{ {s} }}' for p, s in patchspec.items()) + '\n  frontAndBack { type symmetry; }'
    if info['kind'] == 'box':
        Ub = {p: 'type zeroGradient;' for p in ('bottom', 'top', 'left', 'right')}
        nb = {p: 'type zeroGradient;' for p in ('bottom', 'top', 'left', 'right')}
        pb = {'bottom': 'type zeroGradient;', 'top': 'type zeroGradient;', 'left': 'type zeroGradient;', 'right': 'type fixedValue; value uniform 0;'}
    else:
        Ub = {'bottom': 'type noSlip;', 'top': 'type noSlip;', 'left': 'type fixedValue; value uniform (1 0 0);', 'right': 'type zeroGradient;'}
        nwall = 'type fixedValue; value uniform 0;'
        if cfg.get('roughWallBC'):
            # Aupoix & Spalart 2003 Eq. (6): dnuTilda/dn = nuTilda/d at the wall, d = d0 = 0.03 ks.
            # mixed BC with refValue 0, refGradient 0: value = (1-f) nuTilda_c, f = Delta/(d0+Delta), Delta = wall-to-centre distance
            ks = float(cfg['coeffs']['ks']); d0 = 0.03 * ks; dl = float(np.min(y)); f = dl / (d0 + dl)
            nwall = f'type mixed; refValue uniform 0; refGradient uniform 0; valueFraction uniform {f:.17g}; value uniform 0;'
            cfg['roughWall_Delta_d0_f'] = [dl, d0, f]
        nb = {'bottom': nwall, 'top': nwall, 'left': f"type fixedValue; value uniform {3 * info['nu']};", 'right': 'type zeroGradient;'}
        pb = {'bottom': 'type zeroGradient;', 'top': 'type zeroGradient;', 'left': 'type zeroGradient;', 'right': 'type fixedValue; value uniform 0;'}
    nutb = {p: 'type calculated; value uniform 0;' for p in ('bottom', 'top', 'left', 'right')}
    if info['kind'] == 'pchannel':
        for dct in (Ub, nb, pb, nutb): dct['left'] = 'type cyclic;'; dct['right'] = 'type cyclic;'
        pb['bottom'] = pb['top'] = 'type zeroGradient;'
        w(c / 'system/fvOptions', HDR.format(cls='dictionary', loc='system', obj='fvOptions') +
          'momentumSource { type meanVelocityForce; selectionMode all; fields (U); Ubar (1 0 0); }\n')
    w(c / '0/U', HDR.format(cls='volVectorField', loc='0', obj='U') + f'dimensions [0 1 -1 0 0 0 0];\ninternalField {vlist(U)};\nboundaryField {{\n{bc("U", Ub)}\n}}\n')
    w(c / '0/nuTilda', HDR.format(cls='volScalarField', loc='0', obj='nuTilda') + f'dimensions [0 2 -1 0 0 0 0];\ninternalField {slist(nuT)};\nboundaryField {{\n{bc("n", nb)}\n}}\n')
    w(c / '0/nut', HDR.format(cls='volScalarField', loc='0', obj='nut') + f'dimensions [0 2 -1 0 0 0 0];\ninternalField uniform 0;\nboundaryField {{\n{bc("t", nutb)}\n}}\n')
    w(c / '0/p', HDR.format(cls='volScalarField', loc='0', obj='p') + f'dimensions [0 2 -2 0 0 0 0];\ninternalField uniform 0;\nboundaryField {{\n{bc("p", pb)}\n}}\n')
    if cfg.get('betaInit') is not None:
        bb = {p: 'type zeroGradient;' for p in ('bottom', 'top', 'left', 'right')}
        w(c / '0/betaFINuTilda', HDR.format(cls='volScalarField', loc='0', obj='betaFINuTilda') + f"dimensions [0 0 0 0 0 0 0];\ninternalField uniform {cfg['betaInit']};\nboundaryField {{\n{bc('b', bb)}\n}}\n")
    if cfg.get('model') == 'SpalartAllmarasRubberBand':
        # the authors' class reads r and fw (MUST_READ)
        for nm in ('r', 'fw'):
            zb = {p: 'type zeroGradient;' for p in ('bottom', 'top', 'left', 'right')}
            w(c / f'0/{nm}', HDR.format(cls='volScalarField', loc='0', obj=nm) + f"dimensions [0 0 0 0 0 0 0];\ninternalField uniform 0;\nboundaryField {{\n{bc(nm, zb)}\n}}\n")
    np.save(c / 'n11_g.npy', g); np.save(c / 'n11_nuTilda0.npy', nuT); np.save(c / 'n11_U0.npy', U)
    model = cfg.get('model', 'SpalartAllmarasR50')
    opts = ''.join(f'  {k} {v};\n' for k, v in cfg.get('coeffs', {}).items())
    w(c / 'constant/turbulenceProperties', HDR.format(cls='dictionary', loc='constant', obj='turbulenceProperties') +
      f'simulationType RAS;\nRAS {{\n  RASModel {model};\n  turbulence on;\n  printCoeffs on;\n{opts}}}\n')
    import re
    cd = (c / 'system/controlDict').read_text()
    cd = re.sub(r'endTime 1;', f"endTime {cfg.get('endTime', 1)};", cd); cd = re.sub(r'writeInterval 1;', f"writeInterval {cfg.get('writeInterval', 1)};", cd)
    if cfg.get('libs'):
        cd += '\nlibs (' + ' '.join(f'"{l}"' for l in cfg['libs']) + ');\n'
    (c / 'system/controlDict').write_text(cd)
    if cfg.get('ofResidualControl'):
        fs = (c / 'system/fvSolution').read_text()
        fs = fs.replace('SIMPLE {nNonOrthogonalCorrectors 0;', 'SIMPLE {residualControl {p 1e-10; U 1e-10; nuTilda 1e-10;} nNonOrthogonalCorrectors 0;')
        (c / 'system/fvSolution').write_text(fs)
    (c / 'n11_cfg.json').write_text(json.dumps({'field_kind': kind, **cfg}, indent=1))

if __name__ == '__main__':
    if sys.argv[1] == 'mesh': mesh(sys.argv[2], sys.argv[3], int(sys.argv[4]))
    elif sys.argv[1] == 'fields': fields(sys.argv[2], sys.argv[3], json.loads(pathlib.Path(sys.argv[4]).read_text()))
    else: raise SystemExit(__doc__)
