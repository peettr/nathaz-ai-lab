"""Stage a split driver on CRC from immutable private inputs; never run a solver."""
from pathlib import Path
import argparse
import shutil
import re

BASE=Path('/groups/kareem/[用户]/L22_6/L22_6_T11_private')
PARENT=BASE/'cal_split_b999d4d5'

def one(text, old, new):
    if text.count(old)!=1: raise ValueError(f'anchor count for {old!r}')
    return text.replace(old,new,1)

def main(root):
    if root.parent.resolve()!=PARENT.resolve() or not root.name.startswith('smoke_'):
        raise ValueError(root)
    if any((root/name).exists() for name in ('direct','boundTrace','fvmodel','build_cases.py')):
        raise FileExistsError(root)
    old=BASE/'cal_active_4f726757'
    for tree,arm in [('direct','direct'),('boundTrace','direct'),('fvmodel','ref')]:
        dest=root/tree
        shutil.copytree(old/f'formal_{arm}_20261201_01'/tree,dest,ignore=shutil.ignore_patterns('linux*','lnInclude','*.dep'))
    for name in ('build_cases.py','generate_mms.py','grade_T11_v2.py','score_fields.py'):
        shutil.copy2(old/'formal_direct_20261201_01'/name,root/name)
    # Reuse the tested, conservative face-flux constructor, not its SST equations.
    prev=(BASE/'layered/lb3_20261130_01/solver/t11Lb3Foam.C').read_text()
    flux=prev.split('    const label n = ',1)[1].split('    auto coef',1)[0]
    flux='    const label n = '+flux
    flux='\n'.join(l for l in flux.splitlines() if not l.strip().startswith('surfaceScalarField phi('))+'\n'
    header=root/'direct/createFields.H'
    header.write_text(one(header.read_text(),'#include "createPhi.H"','#include "createPhi.H"\nif (t11Frozen)\n{\n'+flux+'}\n'))
    main_src=root/'direct/t11DirectFoam.C'
    t=main_src.read_text()
    t=one(t,'#include "fvCFD.H"','#include "fvCFD.H"\n#include "IFstream.H"\n#include <cmath>')
    t=one(t,'    #include "createFields.H"','    const bool t11Frozen=runTime.controlDict().lookupOrDefault<bool>("t11Frozen",false);\n    const bool t11Direct=runTime.controlDict().lookupOrDefault<bool>("t11Direct",false);\n    #include "createFields.H"')
    # The fixture supplies a zero t11S_U for the fvModel path (never the reference source).
    t=one(t,'        // --- Pressure-velocity SIMPLE corrector\n        {','        // --- Pressure-velocity SIMPLE corrector\n        if (!t11Frozen)\n        {')
    main_src.write_text(t)
    ue=root/'direct/UEqn.H'
    ue.write_text(one(ue.read_text(),'fvm::Su(t11S_U, U)','(t11Direct ? fvm::Su(t11S_U, U) : fvModels.source(U))'))
    # Inventory all staged files, including local template C++ includes and Make dictionaries.
    files=sorted(p for p in root.rglob('*') if p.is_file() and not p.is_symlink())
    for src in files:
        if src.suffix not in ('.H','.C'): continue
        for name in re.findall(r'^\s*#\s*include\s*"([^"]+)"',src.read_text(),re.M):
            oldsrc=old/f'formal_{"ref" if src.relative_to(root).parts[0]=="fvmodel" else "direct"}_20261201_01'/src.relative_to(root)
            if (oldsrc.parent/name).is_file() and not (src.parent/name).is_file():
                raise FileNotFoundError(src.parent/name)
    for tree in ('direct','boundTrace','fvmodel'):
        for file in ('files','options'):
            if not (root/tree/'Make'/file).is_file(): raise FileNotFoundError(root/tree/'Make'/file)
    print(f'Private driver and fixtures staged; {len(files)} files before manifest.')

if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('root',type=Path); main(p.parse_args().root)
