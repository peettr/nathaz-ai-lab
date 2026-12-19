import ast
import csv
import hashlib
import json
import subprocess
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

base = Path(__file__).resolve().parent
parent = base / 'lowfloor_package_2d7e0a3a'
src, dst = parent / 'b13a', parent / 'b13b'

def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def edits(text, *pairs):
    for old, new in pairs:
        assert text.count(old) == 1, old
        text = text.replace(old, new, 1)
    return text

cases = ('F008', 'F128')
with (base / 'replan_frames_v3_8ad16e41.csv').open() as f:
    rows = [r for r in csv.DictReader(f) if r['case'] in cases]
assert {tuple(r[k] for k in ('case','batch','floors','wind','eq')) for r in rows} == {(c,'b34','5','10','10') for c in cases}
assert len(rows) == 2
scope = {c: {k: tuple(range(10)) for k in ('WIND', 'EQ')} for c in cases}
keys = {(c,k,i) for c in cases for k in scope[c] for i in scope[c][k]}
for p in base.glob('*/**/planned_keys.json'):
    assert not keys.intersection(map(tuple,json.loads(p.read_text()))), p
man = {n:h for h,n in (line.split() for line in (src/'inputs.sha256').read_text().splitlines())}
assert all(sha(src/n)==h for n,h in man.items())
dst.mkdir()
for n in man:
    if n not in {'EXPERIMENT_CARD.md','preflight.py','production_wave.py','submit_wave.sh','write_gate.py'}:
        (dst/n).write_bytes((src/n).read_bytes())
s = (src/'production_wave.py').read_text()
line = next(l for l in s.splitlines() if l.startswith('KEYS = '))
assert set(ast.literal_eval(line.split('=',1)[1].strip())) == {'F073','F074'}
(dst/'production_wave.py').write_text(edits(s,(line,f'KEYS = {scope!r}')))
(dst/'preflight.py').write_text((src/'preflight.py').read_text().replace('F073','F008').replace('F074','F128').replace('299000000','140000000'))
(dst/'write_gate.py').write_text(edits((src/'write_gate.py').read_text(),('299000000','140000000')))
(dst/'submit_wave.sh').write_text(edits((src/'submit_wave.sh').read_text(),('B13A','B13B'),('b13a_8ad16e41','b13b_8ad16e41'),('09:00:00','06:00:00'),('299000000','140000000'),('timeout 30600','timeout 19800')))
s = (src/'EXPERIMENT_CARD.md').read_text()
lines = s.splitlines()
lines[0] = '# L26.33 Maxwell 正式生产 b13b（#2d7e0a3a，低层校准第 2 批）'
lines[2] = '① 冻结配置下交付 F008/F128（均 5 层，v3 b34 只拆这两框架）40 个计划响应：' + ', '.join(f'{c} {k}_{i:02d}' for c,a in scope.items() for k,idx in a.items() for i in idx) + '。'
for n in ('production_wave.py','submit_wave.sh'):
    lines[6] = lines[6].replace(sha(src/n),sha(dst/n))
lines[8] = '④ /groups/kareem/[用户]/L26_33_20261208/b13b_8ad16e41；run.stdout / run.exitcode；CO-d9f19913、#67603c75；UGE long 1节点×1槽×1线程、无 PE、4G、0 SU；应用 19800 s、墙钟 6 h；根硬帽 140000000 B / 226 项；作业号见提交台账。'
lines[10] = '⑤ '+datetime.now(ZoneInfo('America/New_York')).isoformat(timespec='seconds')+' 写定。'+lines[10].split(' 写定。',1)[1]
(dst/'EXPERIMENT_CARD.md').write_text('\n'.join(lines)+'\n')
(dst/'inputs.sha256').write_text(''.join(f'{sha(dst/n)}  {n}\n' for n in sorted(man)))
(dst/'planned_keys.json').write_text(json.dumps(sorted(keys),indent=1)+'\n')
for p in dst.glob('*.py'): compile(p.read_bytes(),str(p),'exec')
for cmd in (['bash','-n','submit_wave.sh'],['sha256sum','--quiet','-c','inputs.sha256']):
    subprocess.run(cmd,cwd=dst,check=True)
ns={}; exec((dst/'write_gate.py').read_text(),ns); gate=ns['limits']
gate(140000000-4107,225,450000004107,11)
for a, reason in [((140000000-4106,225,500000000000,11),'byte cap'),((0,226,500000000000,11),'item cap'),((0,0,450000004106,11),'space floor')]:
    try: gate(*a)
    except ns['WriteStop'] as e: assert str(e)==reason
    else: raise AssertionError(reason)
print('40 keys, no prior staged overlap; static hashes/syntax/cap fixtures OK')
