"""Stage L-b2 on CRC without running the solver or modifying L-b1."""
import hashlib
import re
from pathlib import Path

parent = Path('/groups/kareem/[用户]/L22_6/L22_6_T11_private/layered')
base = parent / 'lb1_20261130_01'
root = parent / 'lb2_20261130_01'

def sha(data):
    return hashlib.sha256(data).hexdigest()

def once(text, old, new):
    if text.count(old) != 1:
        raise ValueError(old)
    return text.replace(old, new)

manifest = (base / 'SHA256SUMS').read_bytes()
assert sha(manifest) == '9621e49e55c1c01b338fe8c2930ee889c8cf74f51ad7daface560bc4362442ee'
assert sha((base / 'lb1_metrics.json').read_bytes()) == 'a58be25c3c86573ebd7ab51f28ac107a3c6479fbe03e0b6125b45c8eef93558a'
files = {}
for line in manifest.decode().splitlines():
    digest, name = line.split('  ', 1)
    body = (base / name).read_bytes()
    assert sha(body) == digest, name
    if name.startswith('EXPERIMENT_CARD'):
        continue
    outname = name.replace('lb1', 'lb2').replace('Lb1', 'Lb2')
    text = body.decode().replace(str(base), str(root)).replace('lb1', 'lb2').replace('Lb1', 'Lb2').replace('LB1', 'LB2')
    if name == 'generate_lb0_mms.py':
        text = once(text, 'sink_k=sink_k, sink_o=sink_o, Sk=Sk, So=So)', 'sink_k=sink_k, sink_o=sink_o, Sk=Sk, So=So, CDref=(1-f1.v)*cd.v)')
    if name == 'build_lb1_cases.py':
        text = once(text, '    for v in (centers,*edge.values()):\n', '    for v in (centers,*edge.values()):\n        v[\'So\']=v[\'So\']-v[\'CDref\']\n')
    if name == 'solver/t11Lb1Foam.C':
        text = once(text, '        fvScalarMatrix ke(', '''        // Lag CD with the same pre-update gradients as F1. No F1 safeguard/clipping on the transport term.
        volScalarField cdLive
        (
            IOobject("CDlive",runTime.timeName(),mesh,IOobject::NO_READ,IOobject::NO_WRITE),
            (scalar(1)-f1)*(2*.856)*(tk() & to())/omega
        );
        if (runTime.timeIndex()==1)
            Info<< "LB2_CD_MAXABS " << gMax(mag(cdLive.primitiveField())) << nl;
        fvScalarMatrix ke(''')
        text = once(text, '==po1()+So());', '==po1()+So()+cdLive);')
    if name == 'score_lb1.py':
        text = once(text, "    row={'nz':n}", "    cd = re.search(r'^LB2_CD_MAXABS ([^\\n]+)$',log,re.M)\n    assert cd and 0 < float(cd.group(1)) < float('inf'), 'missing finite nonzero live CD evidence'\n    row={'nz':n}")
    if outname.endswith('.py'):
        compile(text, outname, 'exec')
    files[outname] = text.encode()

assert set(re.findall(r'^\s*#include "([^"]+)"', files['solver/t11Lb2Foam.C'].decode(), re.M)) == {'fvCFD.H','IFstream.H','bound.H','setRootCase.H','createTime.H','createMesh.H'}
assert {'solver/Make/files', 'solver/Make/options', 'solver/t11Lb2Foam.C'} <= files.keys()
root.mkdir(mode=0o700)
for name, body in files.items():
    p = root / name
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open('xb') as f:
        f.write(body)
with (root / 'SHA256SUMS').open('x') as f:
    f.writelines(f'{sha(body)}  {name}\n' for name, body in sorted(files.items()))
print(root, len(files), sha((root / 'SHA256SUMS').read_bytes()))
