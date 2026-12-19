"""Colab-only 2-epoch timing probe; no holdout scoring. Deadline covers staging."""
import datetime as dt, hashlib, json, os, subprocess, sys, time, traceback
from pathlib import Path
R=Path('/content/l2631_d6'); os.chdir(R)
conf=R/'rclone.conf'; root_conf=Path('/root/.config/rclone/rclone.conf')
status={'start':dt.datetime.now(dt.timezone.utc).isoformat()}
deadline=float(sys.argv[1])+5400

def sha(p):
    with p.open('rb') as f: return hashlib.file_digest(f,'sha256').hexdigest()

def run(*a):
    print('STEP',a[0],time.time(),flush=True)
    subprocess.run(list(map(str,a)),check=True,timeout=max(1,deadline-time.time()))

try:
    spec=json.loads((R/'d6_config.json').read_text())
    assert all(sha(R/k)==v for k,v in spec['staged_sha256'].items())
    gpu=subprocess.check_output(['nvidia-smi','--query-gpu=name','--format=csv,noheader'],text=True).strip()
    assert gpu=='NVIDIA L4',gpu
    status['gpu']=gpu
    conf.symlink_to(root_conf)
    run(sys.executable,'-m','pip','install','--disable-pip-version-check','--quiet','netCDF4')
    run(sys.executable,'-u','stage_weatherbench.py')
    assert json.loads(Path('/content/l2631/weatherbench/stage_manifest.json').read_text())==json.loads((R/'stage_manifest_reference.json').read_text())
    e=R/'embeddings'; e.mkdir()
    run('rclone','copy','gdrive:colab_cache/L26.31/d4_latfix/embeddings_l4_v1',e,'--config',conf,'--transfers','4','--tpslimit','5','--stats','30s','--stats-one-line')
    m=e/'manifest_final.json'; assert sha(m)==spec['d4_llm_manifest_sha256']
    chunks=json.loads(m.read_text())['chunks']; assert len(chunks)==115 and sum(x['count'] for x in chunks)==58439
    assert all(sha(e/x['embedding'])==x['embedding_sha256'] for x in chunks)
    run(sys.executable,'-u','train_d6_conditioned.py','--embed',e,'--mismatch','mismatch_v2.json','--out',R/'probe','--drive','gdrive:colab_cache/L26.31/d6/pilot_no_checkpoints','--arms','A1','--seeds','11','--timing-only')
    assert not list((R/'probe').glob('*metrics.json'))
    status.update(exit_code=0, state='timing_only_complete')
except BaseException:
    traceback.print_exc()
    status.update(exit_code=1,state='failed')
finally:
    conf.unlink(missing_ok=True)
    root_conf.unlink(missing_ok=True)
    status['end']=dt.datetime.now(dt.timezone.utc).isoformat()
    with (R/'pilot.finished.json').open('x') as f: json.dump(status,f,indent=2)
sys.exit(status['exit_code'])
