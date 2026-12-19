#!/usr/bin/env python3
"""Exercise the exact v6 worker with only the solver replaced by its stub."""
import os,subprocess,time,pathlib,shutil
root=pathlib.Path('./luw_tmp/run_20261128_1742_v6')
test=root/'local_stub'; assert not test.exists()
test.mkdir(); (test/'payload').symlink_to(root/'payload',target_is_directory=True)
(test/'deadline_epoch').write_text(str(time.time()+1200))
env={**os.environ,'CASEC_REMOTE_ROOT':str(test),'CASEC_STUB':'1','PYTHONPATH':str(root)}
with (root/'local_stub.log').open('x') as f:
    rc=subprocess.run(['python3','-u',str(root/'remote_caseC.py')],env=env,stdout=f,stderr=subprocess.STDOUT,timeout=180).returncode
print('worker stub rc',rc,'marker',(test/'stub.done').exists(),'ack_count',sum('STUB_ACK' in s for s in (test/'run.log').read_text().splitlines()))
raise SystemExit(rc)
