"""Allocated-node smoke: test material force through the OpenSeesPy rate API.
Run separately with stock and isolated libraries. This checks force only;
a separate test must verify the solver's damping tangent.
"""
import argparse
import hashlib
import importlib
import json
import math
from pathlib import Path


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('library', type=Path, help='Expected loaded extension path')
    ap.add_argument('sha256')
    ap.add_argument('--patched', action='store_true')
    args = ap.parse_args()
    ops = importlib.import_module('openseespy.opensees')
    libs = {Path(line.split(maxsplit=5)[5].strip()).resolve()
            for line in Path('/proc/self/maps').read_text().splitlines()
            if len(line.split(maxsplit=5)) == 6 and
            Path(line.split(maxsplit=5)[5].strip()).name == 'opensees.so'}
    lib = args.library.resolve(strict=True)
    if libs != {lib}:
        raise RuntimeError(f'loaded libraries {libs!r}, expected {lib}')
    with lib.open('rb') as f:
        digest = hashlib.file_digest(f, 'sha256').hexdigest()
    if digest != args.sha256:
        raise RuntimeError('loaded library SHA-256 mismatch')
    c, alpha, v0 = 2.3, 0.3159875062365208, 1e-5  # synthetic fixture
    points = (-2., -1., -.75, -.25, 0., .25, .75, 1., 2.)
    rows = []
    for regularized in (False, True) if args.patched else (False,):
        for tag, positive_override in ((1, False), (2, True)):
            if regularized and positive_override:
                continue
            ops.wipe()
            ops.model('basic', '-ndm', 1, '-ndf', 1)
            p = [-v0] if regularized else ([v0] if positive_override else [])
            ops.uniaxialMaterial('Viscous', tag, c, alpha, *p)
            ops.testUniaxialMaterial(tag)
            for x in points:
                v = x*v0
                ops.setStrain(0., v)
                got = float(ops.getStress())
                want = c*v0**(alpha-1)*v if regularized and abs(v)<v0 else math.copysign(c*abs(v)**alpha, v)
                if not math.isclose(got, want, rel_tol=1e-10, abs_tol=1e-14):
                    raise RuntimeError(f'force mismatch regularized={regularized} v={v}: {got} vs {want}')
                rows.append(dict(regularized=regularized, positive_override=positive_override, velocity=v, force=got, expected=want))
    print(json.dumps(dict(library_sha256=digest, force_checks=rows), allow_nan=False))


if __name__ == '__main__':
    main()
