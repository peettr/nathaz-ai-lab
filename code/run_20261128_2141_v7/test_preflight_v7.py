#!/usr/bin/env python3
"""Run actual Case C worker in stub mode; tie-break contract tests."""
import os, subprocess, time, pathlib, json, sys
from extract_caseC import choose_centroid_tiebreak
root=pathlib.Path(__file__).resolve().parent
with (root/'TIEBREAK_STUB_TEST_V7B.log').open('x') as out:
    def record(message): print(message,file=out,flush=True)
    rows=[{'delta_xy_m':[1.0,0.5]}, {'delta_xy_m':[2.0,1.0]}]
    assert choose_centroid_tiebreak([(0,2),(2,2)],rows)==(2,2)
    record('PASS tied maximum (0,2)/(2,2), both axes positive -> (2,2)')
    try: choose_centroid_tiebreak([(2,2)],[{'delta_xy_m':[-1.0,1.0]}])
    except AssertionError as e:
        assert '配准不判' in str(e);record('PASS sign outside maximum -> 配准不判: '+str(e))
    else:raise AssertionError('sign mismatch accepted')
    try: choose_centroid_tiebreak([(0,2),(2,2)],rows+[{'delta_xy_m':[-1.0,1.0]}])
    except AssertionError as e:
        assert '配准不判' in str(e);record('PASS inconsistent components -> 配准不判: '+str(e))
    else:raise AssertionError('inconsistent components accepted')
    record('All three frozen-rule stubs passed')
local=root/'local_stub';assert not local.exists();local.mkdir()
(local/'payload').symlink_to(root/'payload',target_is_directory=True)
(local/'deadline_epoch').write_text(str(time.time()+1200))
env={**os.environ,'CASEC_REMOTE_ROOT':str(local),'CASEC_STUB':'1','PYTHONPATH':str(root)}
with (root/'LOCAL_DRY_RUN_V7.log').open('x') as f:
    p=subprocess.run([sys.executable,'-u',str(root/'remote_caseC.py')],env=env,stdout=f,stderr=subprocess.STDOUT,timeout=240)
logs=(local/'run.log').read_text().splitlines()
ack=[json.loads(x)['case'] for x in logs if 'STUB_ACK' in x]
assert p.returncode==0 and sorted(ack)==['0D','1D','2D'] and (local/'stub.done').is_file(),(p.returncode,ack)
print('worker real execution with solver stub: exit=0, cases=',ack,'marker=',local/'stub.done')
print('tie-break tests:',root/'TIEBREAK_STUB_TEST_V7B.log')
