import concurrent.futures as cf
import hashlib
import json
import random
import subprocess
import time
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

root = Path(__file__).resolve().parent
system = root.parents[2] / 'sessions/system.txt'
base = ['rc-claude-qa', '--caller', 'ideas-claude', '--label', 'L22.6', '--model', 'opus']
expected = {'N':'8a16b035eb261f63b44159a8f11e11320d95365ac940065ab4051ea193374a17','W':'bae5fd0373c80df1b2ea2de35c9a1ce6b9452ff6c863593e2275452ed61876ac'}
prompts = {c:root.parent/'prompts'/f'T02_{c}.txt' for c in expected}

def now():
    return datetime.now(ZoneInfo('America/New_York')).isoformat()

def save(path, data):
    with path.open('x') as out:
        json.dump(data, out, ensure_ascii=False, indent=2)
        out.write('\n')

def one(i, c, block):
    name = f'claude_{c}_b{block}'
    d = root / name
    d.mkdir()
    time.sleep(7*i)
    for attempt in (1, 2):
        raw = d / f'R1_attempt{attempt}.json'
        started = now()
        cmd = base + ['--system', str(system), '--prompt', str(prompts[c]), '--out', str(raw)]
        with (d / f'R1_attempt{attempt}.log').open('x') as log:
            try:
                rc = subprocess.run(cmd, stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT, timeout=1800).returncode
                status = 'completed' if rc == 0 else 'runner_error'
            except subprocess.TimeoutExpired:
                rc, status = None, 'censored'
        record = {'id':name,'attempt':attempt,'started_at':started,'finished_at':now(),'status':status,'exit_code':rc,'raw_path':str(raw),'model_requested':'claude-opus-5-5'}
        save(d / f'R1_attempt{attempt}_meta.json', record)
        print(json.dumps(record, ensure_ascii=False), flush=True)
        if status != 'censored':
            break

def main():
    observed = {c:hashlib.sha256(p.read_bytes()).hexdigest() for c,p in prompts.items()}
    if observed != expected or system.read_text().strip() != '请完整作答。':
        raise SystemExit('Frozen prompt/system check failed')
    cells = [(c,b) for c in 'WN' for b in (1,2)]
    if any((root / f'claude_{c}_b{b}').exists() for c,b in cells):
        raise SystemExit('Existing session directory; stopping to avoid duplicate runs')
    checked = now()
    quo = subprocess.run(base+['--status'], stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=40)
    save(root/'claude_quota_20261130.json', {'checked_at':checked,'command':base+['--status'],'exit_code':quo.returncode,'stdout':quo.stdout,'stderr':quo.stderr})
    print(checked, quo.stdout, quo.stderr, flush=True)
    if quo.returncode:
        raise SystemExit('Could not read the quota')
    quota = json.loads(quo.stdout)
    if not quota.get('ok') or quota.get('account') != 'a' or type(quota.get('week')) not in (int,float) or not 0 <= quota['week'] <= 80:
        raise SystemExit('Claude quota/account gate did not pass')
    seed = 22060220261130
    random.Random(seed).shuffle(cells)
    save(root/'claude_block_order_20261130.json',{'time':now(),'seed':seed,'sha256':observed,'cells':[{'id':f'claude_{c}_b{b}','delay_s':7*i} for i,(c,b) in enumerate(cells)]})
    with cf.ThreadPoolExecutor(max_workers=4) as pool:
        for task in cf.as_completed([pool.submit(one,i,c,b) for i,(c,b) in enumerate(cells)]):
            task.result()

if __name__ == '__main__':
    main()
