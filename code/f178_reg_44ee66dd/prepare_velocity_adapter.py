"""Create a new paired solver adapter from the frozen uninstrumented pilot.py."""
import ast
import sys
from pathlib import Path


def adapt(text):
    def one(old, new):
        nonlocal text
        if text.count(old) != 1:
            raise ValueError(f'unexpected baseline shape: {old}')
        text = text.replace(old, new, 1)

    one('damper=None,keep=False):',
        'damper=None,keep=False,*,v0=None,velocity=None):')
    one("            ops.uniaxialMaterial('Viscous',tag,damper['c'],damper['alpha'])", '''            if v0 is None:
                ops.uniaxialMaterial('Viscous',tag,damper['c'],damper['alpha'])
            else:
                if not math.isfinite(v0) or v0 <= 0:
                    raise ValueError('invalid regularization threshold')
                ops.uniaxialMaterial('Viscous',tag,damper['c'],damper['alpha'],-v0)''')
    one('    fallback_steps=deepest=0', '''    if velocity is not None:
        if not keep or not damper or caps is None or velocity.shape != (len(vals),):
            raise ValueError('invalid velocity recorder')
        di,dj=damper['i'],damper['j']
        axis=np.asarray(graph['xy'][dj])-graph['xy'][di]
        axis=axis/np.linalg.norm(axis)
        def observe(k):
            velocity[k]=sum(float(axis[d-1])*(ops.nodeVel(dj,d)-ops.nodeVel(di,d)) for d in (1,2))
        observe(0)
    fallback_steps=deepest=0''')
    one('    if not math.isclose(ops.getTime(),', '''        if velocity is not None:
            observe(k)
    if not math.isclose(ops.getTime(),''')
    ast.parse(text)
    return text


if __name__ == '__main__':
    # Only use the v0 branch with a separately verified patched binary.
    source, dest = map(Path, sys.argv[1:])
    with dest.open('x') as f:
        f.write(adapt(source.read_text()))
