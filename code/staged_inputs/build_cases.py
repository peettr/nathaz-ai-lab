#!/usr/bin/env python3
"""Build the private grading fixture. No RHS fields are exported in candidate cases."""
import argparse,json
from pathlib import Path
import numpy as np
from generate_mms import evaluate,psi_expr
import sympy as sp

def write(root,path,cls,body):
    p=root/path; p.parent.mkdir(parents=True,exist_ok=True)
    with p.open('x') as f: f.write(f'FoamFile {{ version 2.0; format ascii; class {cls}; object {p.name}; }}\n'+body+'\n')

def foam(values):
    a=np.asarray(values); kind='vector' if a.ndim==2 else 'scalar'
    lines=['('+' '.join(format(x,'.15g') for x in row)+')' for row in a] if kind=='vector' else [format(x,'.15g') for x in a]
    return f'nonuniform List<{kind}> {len(a)}\n(\n'+'\n'.join(lines)+'\n)'

def make_case(root,n,end,private_variant=None):
    root.mkdir(); nx=4*n
    x=(np.arange(nx)+.5)/n; z=(np.arange(n)+.5)/n
    X,Z=np.meshgrid(x,z); f=evaluate(X.ravel(),Z.ravel())
    V=lambda u,w:np.column_stack((u,np.zeros_like(u),w))
    np.save(root/'truth_U.npy',V(f['U'],f['W']),allow_pickle=False)
    np.save(root/'truth_C.npy',np.column_stack((X.ravel(),np.full(X.size,.005),Z.ravel())),allow_pickle=False)
    (root/'case_meta.json').write_text(json.dumps({'endTime':end,'nx':nx,'nz':n})+'\n')
    points={'left':(np.zeros(n),z),'right':(np.full(n,4.),z),'bottom':(x,np.zeros(nx)),'top':(x,np.ones(nx))}
    xx,zz=sp.symbols('x z'); psi=sp.lambdify((xx,zz),psi_expr(xx,zz),'numpy')
    bc={p:evaluate(*c) for p,c in points.items()}
    edges=np.arange(n+1)/n
    for p,s in [('left',0.),('right',4.)]: bc[p]['U']=n*np.diff(psi(s,edges))
    for key,dim,initial in [('U','0 1 -1 0 0 0 0','(2.8 0 0)'),('p','0 2 -2 0 0 0 0','0'),('k','0 2 -2 0 0 0 0','.06'),('omega','0 0 -1 0 0 0 0','4'),('nut','0 2 -1 0 0 0 0','.015')]:
        txt=f'dimensions [{dim}];\ninternalField uniform {initial};\nboundaryField {{\n'
        for p,g in bc.items():
            val=V(g['U'],g['W']) if key=='U' else g.get(key)
            if key=='p': txt+=f'{p} {{ type zeroGradient; }}\n'
            else: txt+=f'{p} {{ type fixedValue; value {foam(val)}; }}\n'
        write(root,'0/'+key,'volVectorField' if key=='U' else 'volScalarField',txt+'sides { type empty; }\n}')
    write(root,'system/blockMeshDict','dictionary',f'''scale 1;
vertices ((0 0 0) (4 0 0) (4 .01 0) (0 .01 0) (0 0 1) (4 0 1) (4 .01 1) (0 .01 1));
blocks (hex (0 1 2 3 4 5 6 7) ({nx} 1 {n}) simpleGrading (1 1 1)); edges ();
boundary (left {{type patch; faces ((0 4 7 3));}} right {{type patch; faces ((1 2 6 5));}}
bottom {{type wall; faces ((0 3 2 1));}} top {{type patch; faces ((4 5 6 7));}}
sides {{type empty; faces ((0 1 5 4) (3 7 6 2));}}); mergePatchPairs ();''')
    write(root,'constant/physicalProperties','dictionary','viscosityModel constant; nu [0 2 -1 0 0 0 0] 1.5e-5;')
    write(root,'constant/momentumTransport','dictionary','simulationType RAS; RAS { model kOmegaSST; turbulence on; printCoeffs on; kOmegaSSTCoeffs { F3 false; b1 0; } }')
    write(root,'constant/fvModels','dictionary','mms { type t11MmsSource; libs ("libt11MmsSource.so"); }')
    if private_variant:
        s=evaluate(X.ravel(),Z.ravel(),private_variant)
        rows=np.column_stack((X.ravel(),np.full(X.size,.005),Z.ravel(),s['Su'],s['Sw'],s['Sk'],s['Somega']))
        if not np.all(np.isfinite(rows)) or np.max(np.abs(s['div']))>1e-12:
            raise ValueError('invalid manufactured reference RHS')
        np.savetxt(root/'constant'/'mms_ref.tsv',rows,header=str(X.size),comments='',fmt='%.17g')
    write(root,'system/controlDict','dictionary',f'''application simpleFoam; startFrom startTime; startTime 0; stopAt endTime; endTime {end}; deltaT 1;
writeControl timeStep; writeInterval {end}; purgeWrite 0; writeFormat ascii; writePrecision 15; writeCompression off; runTimeModifiable false;''')
    write(root,'system/fvSchemes','dictionary','''ddtSchemes {default steadyState;} gradSchemes {default Gauss linear;}
    divSchemes {default none; div(phi,U) Gauss linear; div(phi,k) Gauss linear; div(phi,omega) Gauss linear; div((nuEff*dev2(T(grad(U))))) Gauss linear;}
    laplacianSchemes {default Gauss linear corrected;} interpolationSchemes {default linear;} snGradSchemes {default corrected;} wallDist {method meshWave;}''')
    write(root,'system/fvSolution','dictionary','''solvers {p {solver GAMG; smoother GaussSeidel; tolerance 1e-11; relTol 0.01;} "(U|k|omega)" {solver smoothSolver; smoother symGaussSeidel; tolerance 1e-12; relTol 0.01;}}
    SIMPLE {nNonOrthogonalCorrectors 0; consistent yes; pRefCell 0; pRefValue 0;}
    relaxationFactors {fields {p 0.3;} equations {U 0.65; k 0.5; omega 0.5;}}''')

if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('output',type=Path); p.add_argument('--end',type=int,default=6000); p.add_argument('--smoke',action='store_true'); p.add_argument('--private-variant',choices=['ref','no_cd','wzero']); a=p.parse_args(); a.output.mkdir()
    for n in ((16,) if a.smoke else (16,32,64,128)): make_case(a.output/f'n{n}',n,a.end,a.private_variant)
