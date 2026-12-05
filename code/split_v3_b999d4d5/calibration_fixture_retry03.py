"""Stage only in private CRC calibration roots with original MMS helpers."""
import argparse
import json
import re
from pathlib import Path
import numpy as np
from build_cases import make_case, foam, write
from generate_mms import evaluate, primitive, psi_expr
import sympy as sp

ARMS = ('ref', 'direct', 'no_cd', 'wzero')
BC = 'boundaryField { left { type zeroGradient; } right { type zeroGradient; } top { type zeroGradient; } bottom { type zeroGradient; } sides { type empty; } }'

def replace(path, key, value):
    old = path.read_text()
    if old.count(key) != 1:
        raise ValueError(f'{path}: missing or ambiguous {key!r}')
    path.write_text(old.replace(key, value, 1))

def select_direct_model(text):
    for pattern in (r"(\bmodel\s+)kOmegaSST(\s*;)",
                    r"(\b)kOmegaSSTCoeffs(\s*\{)"):
        target = "t11DirectSSTCoeffs" if "Coeffs" in pattern else "t11DirectSST"
        text, count = re.subn(pattern, lambda m: m[1] + target + m[2], text)
        if count != 1:
            raise ValueError(f"expected one momentumTransport match, got {count}: {pattern}")
    return text


def build(case, arm, mode, n, end, interval):
    if end < interval or end % interval:
        raise ValueError('endTime must align with the checkpoint interval')
    make_case(case, n, end)
    cc = np.load(case/'truth_C.npy', allow_pickle=False)
    x, z = cc[:, 0], cc[:, 2]
    u, w, _, _ = primitive()(x, z)
    exact = evaluate(x, z)
    vec = lambda a, b: np.column_stack((a, np.zeros_like(x), b))
    for name, values in [('U', vec(u[0], w[0])), ('nut', exact['nut']), ('k', exact['k']), ('omega', exact['omega'])]:
        f = case/'0'/name
        s = f.read_text()
        head, rest = s.split('internalField ', 1)
        f.write_text(head+'internalField '+foam(values)+';'+rest.split(';',1)[1])
    ctrl = case/'system/controlDict'
    replace(ctrl, f'writeInterval {end};', f'writeInterval {interval};')
    with ctrl.open('a') as f:
        f.write(f'\nt11Frozen {str(mode == "kw").lower()};\nt11Direct {str(arm == "direct").lower()};\n')
    if mode == 'up':
        # The old L-a used constant kinematic viscosity 0.1, not nu+nut.
        adv_w = 0. if arm == 'wzero' else w[0]
        mom = lambda f: u[0]*f[1]+adv_w*f[2]-0.1*(f[3]+f[5])
        su = vec(mom(u), np.zeros_like(x) if arm == 'wzero' else mom(w))
        sk, so = np.zeros_like(x), np.zeros_like(x)
        replace(case/'constant/physicalProperties', '1.5e-5;', '0.1;')
        (case/'constant/momentumTransport').write_text('FoamFile { version 2.0; format ascii; class dictionary; object momentumTransport; }\nsimulationType laminar; laminar { model Stokes; }\n')
    else:
        d = evaluate(x, z, 'ref' if arm == 'direct' else arm)
        su, sk, so = vec(d['Su'], d['Sw']), d['Sk'], d['Somega']
        if arm == 'direct':
            dictionary = case/'constant/momentumTransport'
            dictionary.write_text(select_direct_model(dictionary.read_text()))
        i, j = np.meshgrid(np.arange(4*n+1)/n, np.arange(n+1)/n)
        xx, zz = sp.symbols('x z')
        table = sp.lambdify((xx, zz), psi_expr(xx, zz), 'numpy')(i, j).ravel()
        if not np.isfinite(table).all():
            raise ValueError('non-finite frozen flux potential')
        (case/'constant/psiPoints').write_text(f'{table.size}\n(\n'+'\n'.join(format(x,'.17g') for x in table)+'\n)\n')
    if not all(np.isfinite(q).all() for q in (su,sk,so)):
        raise ValueError('non-finite calibration forcing')
    if arm == 'direct':
        (case/'constant/fvModels').write_text('FoamFile { version 2.0; format ascii; class dictionary; object fvModels; }\n')
        for field, value, dim, cls in [('U',su,'0 1 -2 0 0 0 0','volVectorField'),('k',sk,'0 2 -3 0 0 0 0','volScalarField'),('omega',so,'0 0 -2 0 0 0 0','volScalarField')]:
            write(case,'constant/t11S_'+field,cls,f'dimensions [{dim}];\ninternalField {foam(value)};\n{BC}')
    else:
        np.savetxt(case/'constant/mms_ref.tsv', np.column_stack((cc,su[:,0],su[:,2],sk,so)), header=str(len(x)), comments='', fmt='%.17g')
        for field, value, dim, cls in [('U','(0 0 0)','0 1 -2 0 0 0 0','volVectorField'),('k','0','0 2 -3 0 0 0 0','volScalarField'),('omega','0','0 0 -2 0 0 0 0','volScalarField')]:
            write(case,'constant/t11S_'+field,cls,f'dimensions [{dim}];\ninternalField uniform {value};\n{BC}')
    return dict(arm=arm, mode=mode, n=n, end=end, interval=interval)

if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('case',type=Path); p.add_argument('arm',choices=ARMS); p.add_argument('mode',choices=('up','kw')); p.add_argument('n',type=int); p.add_argument('end',type=int); p.add_argument('interval',type=int); a=p.parse_args()
    print(json.dumps(build(a.case,a.arm,a.mode,a.n,a.end,a.interval),allow_nan=False))
