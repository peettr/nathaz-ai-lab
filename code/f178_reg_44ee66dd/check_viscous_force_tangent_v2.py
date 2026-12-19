"""Allocated-node test of the actual OpenSees force and damping tangent."""
import argparse
import hashlib
import importlib.util
import json
import math
from pathlib import Path


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('library', type=Path)
    parser.add_argument('sha256')
    parser.add_argument('--patched', action='store_true')
    args = parser.parse_args()
    library = args.library.resolve(strict=True)
    with library.open('rb') as fp:
        digest = hashlib.file_digest(fp, 'sha256').hexdigest()
    if digest != args.sha256:
        raise RuntimeError('library SHA-256 mismatch before import')
    spec = importlib.util.spec_from_file_location('opensees', library)
    ops = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(ops)
    mapped = {Path(parts[5]).resolve() for parts in (s.split(maxsplit=5) for s in Path('/proc/self/maps').read_text().splitlines()) if len(parts) == 6 and Path(parts[5]).name in ('opensees.so', 'OpenSeesPy.so')}
    if mapped != {library}:
        raise RuntimeError(f'wrong library mappings: {mapped!r}')
    c, alpha, v0 = 2.3, 0.3159875062365208, 1e-5
    rows = []
    cases = [('default', [], 1e-11), ('positive', [v0], v0)]
    if args.patched:
        cases.append(('patched', [-v0], v0))
    for mode, argv, minvel in cases:
        ops.wipe()
        ops.model('basic', '-ndm', 1, '-ndf', 1)
        ops.uniaxialMaterial('Viscous', 1, c, alpha, *argv)
        ops.testUniaxialMaterial(1)
        for x in (-2., -1.01, -1., -.99, -.25, 0., .25, .99, 1., 1.01, 2.):
            v = x * v0
            ops.setStrain(0., v)
            force, tangent = float(ops.getStress()), float(ops.getDampTangent())
            inside = mode == 'patched' and abs(v) < v0
            ref_force = c * v0 ** (alpha - 1) * v if inside else math.copysign(c * abs(v) ** alpha, v)
            ref_tangent = c * v0 ** (alpha - 1) if inside else alpha * c * max(abs(v), minvel) ** (alpha - 1)
            for got, want in ((force, ref_force), (tangent, ref_tangent)):
                if not math.isclose(got, want, rel_tol=1e-10, abs_tol=1e-14):
                    raise RuntimeError(f'{mode=} {v=}: observed {got} expected {want}')
            rows.append(dict(mode=mode, velocity=v, force=force, tangent=tangent, expected_force=ref_force, expected_tangent=ref_tangent))
    print(json.dumps(dict(library=str(library), sha256=digest, points=rows), allow_nan=False))


if __name__ == '__main__':
    main()
