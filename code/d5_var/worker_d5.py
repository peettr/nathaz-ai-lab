"""Bounded one-session staging, training and scoring; terminal marker includes failures."""
from pathlib import Path
import datetime as dt
import json, subprocess, sys, time, traceback

r = Path('/content/l2631')
o = r/'output'
o.mkdir(exist_ok=True)
config = json.loads((r/'d5_config.json').read_text())
deadline = float(sys.argv[1]) + config['session_limit_h']*3600
result = {'worker_start': dt.datetime.now(dt.timezone.utc).isoformat()}


def run(*args):
    subprocess.run([sys.executable, '-u', *map(str,args)], cwd=r,
                   timeout=max(1, deadline-time.time()), check=True)


try:
    run('-m','pip','install','--disable-pip-version-check','--quiet','netCDF4')
    run('stage_weatherbench.py')
    observed=json.loads((r/'weatherbench/stage_manifest.json').read_text())
    assert observed==json.loads((r/'stage_manifest_reference.json').read_text()), 'archive provenance differs'
    run('train_d5.py','--epochs',config['epochs'],'--batch',64)
    run('sigma_d5.py',o,o/'sigma_d5.json')
    result.update(status='success', exit_code=0)
except BaseException:
    error=traceback.format_exc()
    print(error,flush=True)
    result.update(status='failed', exit_code=1, error=error)
finally:
    result['worker_end']=dt.datetime.now(dt.timezone.utc).isoformat()
    with (r/'worker.finished.json').open('x') as fd: json.dump(result,fd,indent=2)
