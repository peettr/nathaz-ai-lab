#!/usr/bin/env python3
"""Synthetic-only test: real write checks and checkpoint resume under injected limits."""
import concurrent.futures
import json
import os
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import full_v6_r2_diskguard as w
import smoke_v6

ARTIFACTS = ('gates_v6.json', 'attr_signed_regions.npz', 'predictions_frozen.csv')


def run_case(root, name):
    case = root / name
    case.mkdir()
    os.chdir(case)
    stage = case / 'stage'
    original = w.StageStore.check_write
    limit = w.WRITE_LIMIT
    real_statvfs = w.os.statvfs

    def guarded(self, size):
        if not (stage / 'fold_01_result.pkl.gz').exists():
            return original(self, size)
        if name == 'attempt_bytes':
            with patch.object(w, 'WRITE_LIMIT', 1_048_577):
                return original(self, size)
        if name == 'group_available':
            with patch.object(w.os, 'statvfs', return_value=SimpleNamespace(f_bavail=449_999_999_999, f_frsize=1)):
                return original(self, size)
        return original(self, size)

    def run():
        return w.run(root/'synthetic.csv', root/'synthetic.npz', 'out', 180,
                     fixture=True, stage_dir=stage, write_root=case)

    assert limit == 900_000_000 and real_statvfs is w.os.statvfs
    if name != 'reference':
        try:
            with patch.object(w.StageStore, 'check_write', guarded):
                run()
        except w.GuardStop as exc:
            expected = {'attempt_bytes': 'r2 write cap', 'group_available': 'group Available below 450e9 B'}[name]
            assert expected in str(exc), exc
        else:
            raise AssertionError(f'{name}: stop not triggered')
        p = json.loads((stage/'progress.json').read_text())
        assert p['state']=='interrupted' and p['last_completed']=='fold_01_result'
        assert p['access']==dict(sealed_attempted=0,sealed_opened=0,dev_opened=9,dev_decoded=9)
        assert not (case/'out'/'gates_v6.json').exists()
        snap = {f.name: (f.read_bytes(),f.stat().st_mtime_ns) for f in stage.glob('*.pkl.gz')}
        assert len(snap) >= 40
        print(f'{name}: durable progress and audit before exit: {p}', flush=True)
    run()
    receipt = json.loads((stage/'first_fold_write_projection.json').read_text())
    assert len(receipt['model_sample_bytes']) == 20 and len(receipt['attribution_sample_bytes']) == 2
    assert 0 < receipt['projected_new_bytes'] <= 900_000_000
    if name != 'reference':
        assert all((stage/k).read_bytes()==b and (stage/k).stat().st_mtime_ns==m for k,(b,m) in snap.items())
        print(f'{name}: {len(snap)} original checkpoints reused untouched', flush=True)
    print(f'{name}: first-fold projection {receipt["projected_new_bytes"]} B (synthetic only)', flush=True)
    return case


def worker(root, name):
    # Synthetic capacity is injected for the baseline too: never rely on local FS capacity.
    # Both drivers import the same gate0 module and install their own counter hook.
    # Bind the tested driver's hook in each worker instead of inheriting the v6 hook.
    with patch.object(w.gate0, 'spatial_match', w.spatial_match_robust), patch.object(
        w.os, 'statvfs', return_value=SimpleNamespace(f_bavail=500_000_000_000, f_frsize=1)
    ):
        return run_case(root, name)


def main(base):
    root = base/'runroot'
    root.mkdir()
    smoke_v6.main(root)
    names = ('reference', 'attempt_bytes', 'group_available')
    with concurrent.futures.ProcessPoolExecutor(max_workers=3) as pool:
        ref, *resumed = pool.map(worker, [root]*3, names)
    for case in resumed:
        for name in ARTIFACTS:
            assert (ref/'out'/name).read_bytes()==(case/'out'/name).read_bytes(), name
        print(f'{case.name}: JSON, NPZ and prediction CSV byte-identical to uninterrupted run', flush=True)
    old = json.loads((root/'out'/'gates_v6.json').read_text())
    new = json.loads((ref/'out'/'gates_v6.json').read_text())
    old['predictions']['path'] = new['predictions']['path']
    assert old==new, {k: (old.get(k), new.get(k)) for k in old.keys() | new.keys() if old.get(k) != new.get(k)}
    for name in ARTIFACTS[1:]:
        assert (root/'out'/name).read_bytes()==(ref/'out'/name).read_bytes()
    print('Scientific output byte parity for NPZ/CSV and semantic JSON parity with v6 on synthetic fixture', flush=True)


if __name__ == '__main__':
    main(Path(sys.argv[1]).resolve())
