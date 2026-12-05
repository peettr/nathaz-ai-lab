#!/usr/bin/env python3
"""R50.2 S0-c G0（v2：加 C3 用的 medium5 / fine10 两档，首层 d0/5、d0/10；其余同 g0_case.py）：空域 ABL 算例（v1 两档背景网格去掉建筑，地面首层按 N11 K4 要求加密）。
用法：g0_case.py <case> <grade medium|fine> <config C1|C2> [np]
- 域与水平分辨率同 v1 two/<grade>：x ∈ [−48, 136]，y ∈ [−48, 48]，z ∈ [0, 64]；medium 150×80，fine 202×108。
- z 向几何分档：medium 58 层、首层 d0；fine 78 层、首层 d0/2（d0 = z0，见下）。
- 来流（S0c 计划 §B）：TPU 低层库 α = 0.20 拟合 → z0 = 0.0401 m、u* = 0.7925 m/s（z ∈ [1, 48] m，g0_z0_fit.json）；
  U = u*/κ ln((z+z0)/z0)，ν̃ = κ u* (z+z0)。地面 SA 粗糙壁 Boeing 扩展，h_s = z0/0.03 使 d0 = 0.03 h_s = z0（SA 对数层平衡解精确一致）。
  地面 ν̃：Aupoix–Spalart 式 6（mixed，f = Δ/(d0+Δ)，Δ = 首层中心高度）；壁面 ν_t 由模型施加（build2）。
- 顶面：C1 = 给定入口剖面值（U、ν̃ fixedValue 取 z = 64 m 值）；C2 = 给定剪应力（U：fixedShearStress τ = (−u*², 0, 0)… 见下；ν̃：fixedGradient κu*）。
- 侧面 symmetryPlane；出口 p = 0，U、ν̃ zeroGradient。ν = 1.5e-5（足尺空气）。SA 常数不改。"""
import sys, json, math, pathlib
import numpy as np
K = 0.41; Z0 = 0.040107823683847646; US = 0.7924658349575854; NU = 1.5e-5
HS = Z0 / 0.03; D0 = 0.03 * HS
HDR = 'FoamFile {{ version 2.0; format ascii; class {c}; location "{l}"; object {o}; }}\n'
def w(p, s): p = pathlib.Path(p); p.parent.mkdir(parents=True, exist_ok=True); p.write_text(s)
def grading(first, total, n):
    """几何分档：首层 first、总高 total、n 层 → 公比 r 与 blockMesh 的 expansion = r^(n-1)。"""
    lo, hi = 1.0 + 1e-9, 2.0
    for _ in range(200):
        r = 0.5 * (lo + hi); s = first * (r ** n - 1) / (r - 1)
        lo, hi = (r, hi) if s < total else (lo, r)
    return r, r ** (n - 1)
case, grade, cfgname = sys.argv[1:4]; npr = int(sys.argv[4]) if len(sys.argv) > 4 else 1
nx, ny, nz, first = {'medium': (150, 80, 58, D0), 'fine': (202, 108, 78, D0 / 2), 'medium5': (150, 80, 70, D0 / 5), 'fine10': (202, 108, 96, D0 / 10)}[grade]
r, expn = grading(first, 64.0, nz)
c = pathlib.Path(case)
w(c / 'system/blockMeshDict', HDR.format(c='dictionary', l='system', o='blockMeshDict') + f'''convertToMeters 1;
vertices ((-48 -48 0) (136 -48 0) (136 48 0) (-48 48 0) (-48 -48 64) (136 -48 64) (136 48 64) (-48 48 64));
blocks (hex (0 1 2 3 4 5 6 7) ({nx} {ny} {nz}) simpleGrading (1 1 {expn!r}));
edges ();
boundary (
 inlet {{ type patch; faces ((0 4 7 3)); }}
 outlet {{ type patch; faces ((1 2 6 5)); }}
 sideNeg {{ type symmetryPlane; faces ((0 1 5 4)); }}
 sidePos {{ type symmetryPlane; faces ((3 7 6 2)); }}
 top {{ type patch; faces ((4 5 6 7)); }}
 ground {{ type wall; faces ((0 3 2 1)); }}
);
''')
w(c / 'system/controlDict', HDR.format(c='dictionary', l='system', o='controlDict') +
  'application DASimpleFoam; startFrom startTime; startTime 0; stopAt endTime; endTime 20000; deltaT 1;\n'
  'writeControl timeStep; writeInterval 20000; purgeWrite 0; writeFormat ascii; writePrecision 12; writeCompression off;\n'
  'timeFormat general; timePrecision 8; runTimeModifiable false;\n')
w(c / 'system/fvSchemes', HDR.format(c='dictionary', l='system', o='fvSchemes') + '''
ddtSchemes {default steadyState;}
gradSchemes {default Gauss linear;}
divSchemes {default none; div(pc) bounded Gauss upwind; div(phi,U) bounded Gauss linearUpwind grad(U);
            div(phi,nuTilda) bounded Gauss upwind; div((nuEff*dev2(T(grad(U))))) Gauss linear;}
laplacianSchemes {default Gauss linear corrected;}
interpolationSchemes {default linear;}
snGradSchemes {default corrected;}
wallDist {method meshWave;}
''')
w(c / 'system/fvSolution', HDR.format(c='dictionary', l='system', o='fvSolution') + '''
solvers { p {solver GAMG; tolerance 1e-12; relTol 0.05; smoother GaussSeidel; maxIter 100;}
  "(U|nuTilda)" {solver smoothSolver; smoother GaussSeidel; tolerance 1e-14; relTol 0.1; maxIter 50;} }
SIMPLE {nNonOrthogonalCorrectors 0; consistent no;}
relaxationFactors {fields {p 0.3;} equations {"(U|nuTilda)" 0.7;}}
''')
w(c / 'system/decomposeParDict', HDR.format(c='dictionary', l='system', o='decomposeParDict') + f'numberOfSubdomains {npr};\nmethod scotch;\n')
w(c / 'constant/transportProperties', HDR.format(c='dictionary', l='constant', o='transportProperties') + f'transportModel Newtonian;\nnu [0 2 -1 0 0 0 0] {NU!r};\nPr 0.71;\nPrt 0.85;\n')
w(c / 'constant/turbulenceProperties', HDR.format(c='dictionary', l='constant', o='turbulenceProperties') +
  f'simulationType RAS;\nRAS {{\n  RASModel SpalartAllmarasR50;\n  turbulence on;\n  printCoeffs on;\n  ks {HS!r};\n}}\n')
# inlet profile written as codedFixedValue is not available in AD builds -> nonuniform lists from face centres after blockMesh (g0_inlet.py)
Delta = first / 2.0; f = Delta / (D0 + Delta)
Utop = US / K * math.log((64 + Z0) / Z0); nTop = K * US * (64 + Z0)
topU = {'C1': f'type fixedValue; value uniform ({Utop!r} 0 0);', 'C2': f'type fixedShearStress; tau ({-US**2!r} 0 0); value uniform ({Utop!r} 0 0);'}[cfgname]
topN = {'C1': f'type fixedValue; value uniform {nTop!r};', 'C2': f'type fixedGradient; gradient uniform {K*US!r}; value uniform {nTop!r};'}[cfgname]
def fld(name, cls, dim, internal, inlet, outlet, top, ground):
    return HDR.format(c=cls, l='0', o=name) + f'''dimensions {dim};
internalField {internal};
boundaryField {{
 inlet {{ {inlet} }}
 outlet {{ {outlet} }}
 "(sideNeg|sidePos)" {{ type symmetryPlane; }}
 top {{ {top} }}
 ground {{ {ground} }}
}}
'''
w(c / '0.orig/U', fld('U', 'volVectorField', '[0 1 -1 0 0 0 0]', f'uniform ({Utop*0.8!r} 0 0)', 'type fixedValue; value $INLET_U;', 'type zeroGradient;', topU, 'type noSlip;'))
w(c / '0.orig/nuTilda', fld('nuTilda', 'volScalarField', '[0 2 -1 0 0 0 0]', f'uniform {K*US*10!r}', 'type fixedValue; value $INLET_NT;', 'type zeroGradient;', topN,
  f'type mixed; refValue uniform 0; refGradient uniform 0; valueFraction uniform {f!r}; value uniform 0;'))
w(c / '0.orig/p', fld('p', 'volScalarField', '[0 2 -2 0 0 0 0]', 'uniform 0', 'type zeroGradient;', 'type fixedValue; value uniform 0;', 'type zeroGradient;', 'type zeroGradient;'))
w(c / '0.orig/nut', fld('nut', 'volScalarField', '[0 2 -1 0 0 0 0]', 'uniform 0', 'type calculated; value uniform 0;', 'type calculated; value uniform 0;', 'type calculated; value uniform 0;', 'type calculated; value uniform 0;'))
meta = {'grade': grade, 'config': cfgname, 'nx': nx, 'ny': ny, 'nz': nz, 'first_cell': first, 'ratio': r, 'expansion': expn,
        'z0': Z0, 'u_star': US, 'hs': HS, 'd0': D0, 'Delta': Delta, 'valueFraction': f, 'nu': NU, 'np': npr}
(c / 'g0_meta.json').write_text(json.dumps(meta, indent=1)); print(json.dumps(meta))
