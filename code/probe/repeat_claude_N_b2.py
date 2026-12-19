import json, subprocess, sys
from datetime import datetime
from zoneinfo import ZoneInfo
from generate_claude_20261130 import root, base, system, prompts, expected, save
import hashlib
assert hashlib.sha256(prompts['N'].read_bytes()).hexdigest() == expected['N']
assert system.read_text().strip() == '请完整作答。'
d = root/'claude_N_b2'/'repeat_20261130'
d.mkdir()
tz = ZoneInfo('America/New_York')
def now(): return datetime.now(tz).isoformat()
checked = now()
r = subprocess.run(base+['--status'],capture_output=True,text=True,timeout=40)
save(d/'quota.json',dict(checked_at=checked,stdout=r.stdout,stderr=r.stderr,exit_code=r.returncode))
print(checked,r.stdout,r.stderr,flush=True)
r.check_returncode()
q = json.loads(r.stdout)
assert q.get('ok') and q.get('account') == 'a' and type(q.get('week')) in (int,float) and 0 <= q['week'] <= 80
start = now()
with (d/'R1_attempt1.log').open('x') as f:
    try:
        rc = subprocess.run(base+['--system',str(system),'--prompt',str(prompts['N']),'--out',str(d/'R1_attempt1.json')],stdin=subprocess.DEVNULL,stdout=f,stderr=subprocess.STDOUT,timeout=1800).returncode
    except subprocess.TimeoutExpired:
        rc = 124
save(d/'R1_attempt1_meta.json',dict(started_at=start,finished_at=now(),exit_code=rc,model_requested='claude-opus-5-5'))
sys.exit(rc)
