"""Fail-closed adapter for the frozen v2 validator. Run before time stepping.
Reference must be independently constructed and include frozen BC overlays.
"""
import csv
import hashlib
import json
from pathlib import Path
import numpy as np
from validate_geometry import verify_mask


def sha(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()


def main():
    evidence = {'pass_all': False}
    try:
        cfg = json.loads(Path('production_gate.json').read_text())
        nx, ny, nz = (int(x) for x in cfg['dims_xyz'])
        native, reference = Path('production_flags.u8'), Path('reference_solid.npy')
        if min(nx, ny, nz) <= 0 or native.stat().st_size != nx * ny * nz:
            raise ValueError('wrong native flag byte count')
        ref = np.load(reference, mmap_mode='r', allow_pickle=False)
        if ref.dtype != np.bool_ or ref.shape != (nz, ny, nx):
            raise ValueError('wrong reference type or shape')
        ref_hash = sha(reference)
        if ref_hash != cfg['reference_sha256']:
            raise ValueError('reference SHA mismatch')
        flags = np.memmap(native, dtype=np.uint8, mode='r', shape=(nz, ny, nx))
        evidence['native_sha256'] = sha(native)
        evidence['reference_sha256'] = ref_hash
        report, rows = verify_mask(cfg['case'], (flags & 1) != 0, ref, cfg['z0'], cfg['dx'], cfg['ground'])
        with Path('production_geometry_layers.csv').open('x') as f:
            w = csv.DictWriter(f, list(rows[0]))
            w.writeheader()
            w.writerows(rows)
        evidence.update(report)
    except Exception as exc:
        evidence['error'] = str(exc)
    with Path('production_geometry_gate.json').open('x') as f:
        json.dump(evidence, f, indent=2, allow_nan=False)
    print(json.dumps(evidence), flush=True)
    return 0 if evidence['pass_all'] else 2


if __name__ == '__main__':
    raise SystemExit(main())
