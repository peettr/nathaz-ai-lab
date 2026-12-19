#!/usr/bin/env python3
"""Synthetic-only resume integration test, in a disposable working directory."""
import json
import os
import signal
import subprocess
import sys
import time
from pathlib import Path

import smoke_v6

HERE = Path(__file__).resolve().parent


def child(root, case, stage_dir):
    args = [sys.executable, '-c', '''import sys
from full_v6_r2 import GuardStop, run
try:
    run(sys.argv[1], sys.argv[2], 'out', 120, fixture=True, stage_dir=sys.argv[3])
except GuardStop as exc:
    print(exc, flush=True)
    sys.exit(75)
''', str(root/'synthetic.csv'), str(root/'synthetic.npz'), str(stage_dir)]
    env = dict(os.environ, PYTHONPATH=str(HERE))
    return subprocess.Popen(args, cwd=case, env=env, start_new_session=True)


def wait(proc):
    assert proc.wait(timeout=120) == 0


def main(root):
    # Reuse the original test/data generator and check the unchanged worker as reference.
    smoke_v6.main(root)
    for name in ('uninterrupted','resumed','kill_resumed'):
        (root/name).mkdir()
    uninterrupted = root/'uninterrupted'
    wait(child(root, uninterrupted, uninterrupted/'stage'))
    for name, sig in (('resumed', signal.SIGTERM), ('kill_resumed', signal.SIGKILL)):
        case = root/name
        stage = case/'stage'
        proc = child(root, case, stage)
        try:
            end = time.monotonic()+90
            while not (stage/'ref_ebm_00.pkl.gz').is_file():
                if proc.poll() is not None or time.monotonic() >= end:
                    raise AssertionError(f'{name}: failed to reach first per-seed attribution: rc={proc.poll()}')
                time.sleep(.01)
            os.kill(proc.pid,sig)
            assert proc.wait(timeout=30) == (75 if sig==signal.SIGTERM else -sig)
            assert not (case/'out'/'gates_v6.json').exists()
            snapshots = {p.name:(p.read_bytes(),p.stat().st_mtime_ns) for p in stage.glob('*.pkl.gz')}
            assert 'ref_ebm_00.pkl.gz' in snapshots and len(snapshots) > 100
            if sig==signal.SIGTERM:
                progress = json.loads((stage/'progress.json').read_text())
                assert progress['state']=='interrupted' and progress['access']==dict(sealed_attempted=0,sealed_opened=0,dev_opened=9,dev_decoded=9)
                print('Guard SIGTERM:', progress, flush=True)
            wait(child(root,case,stage))
            assert all((stage/k).read_bytes()==b and (stage/k).stat().st_mtime_ns==m for k,(b,m) in snapshots.items())
            for artifact in ('gates_v6.json','attr_signed_regions.npz','predictions_frozen.csv'):
                assert (case/'out'/artifact).read_bytes()==(uninterrupted/'out'/artifact).read_bytes(), artifact
            print(f'{name}: {len(snapshots)} checkpoints reused unchanged; final JSON, NPZ and CSV byte-identical', flush=True)
        finally:
            if proc.poll() is None:
                proc.kill(); proc.wait()
    a = json.loads((root/'out'/'gates_v6.json').read_text())
    b = json.loads((uninterrupted/'out'/'gates_v6.json').read_text())
    a['predictions']['path'] = b['predictions']['path']
    assert a==b, 'scientific parity with v6 failed'
    for artifact in ('attr_signed_regions.npz','predictions_frozen.csv'):
        assert (root/'out'/artifact).read_bytes()==(uninterrupted/'out'/artifact).read_bytes(), artifact
    print('Original v6 parity: JSON matching after path normalization and raw NPZ/CSV matching', flush=True)
    print('Stage payload:', sum(p.stat().st_size for p in (uninterrupted/'stage').iterdir()), 'bytes', flush=True)


if __name__=='__main__':
    main(Path(sys.argv[1]).resolve())
