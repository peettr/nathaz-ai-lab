import csv, hashlib, json, subprocess
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

base = Path(__file__).resolve().parent
parent = base / 'lowfloor_package_2d7e0a3a'
src = parent / 'b13b'
sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
manifest = {n:h for h,n in (l.split() for l in (src/'inputs.sha256').read_text().splitlines())}
assert all(sha(src/n)==h for n,h in manifest.items())
plan = list(csv.DictReader((base/'replan_frames_v3_8ad16e41.csv').open()))
old = set()
for p in base.glob('*/**/planned_keys.json'):
    old.update(map(tuple,json.loads(p.read_text())))
for batch, cases, floor, origin, cap in [('b13c',('F023','F143'),8,'b34',192000000),('b13d',('F050','F051'),11,'b23',244000000)]:
    rows = [r for r in plan if r['case'] in cases]
    assert len(rows)==2 and {tuple(r[k] for k in ('case','batch','floors','wind','eq')) for r in rows}=={(c,origin,str(floor),'10','10') for c in cases}
    keys = {(c,k,i) for c in cases for k in ('WIND','EQ') for i in range(10)}
    assert len(keys)==40 and not keys & old
    old.update(keys)
    dest = parent/batch
    dest.mkdir()
    for n in manifest:
        p = src/n
        data = p.read_bytes()
        if n in ('submit_wave.sh','production_wave.py','preflight.py','write_gate.py','EXPERIMENT_CARD.md'):
            for a,b in [('b13b',batch),('B13B',batch.upper()),('F008',cases[0]),('F128',cases[1]),('140000000',str(cap)),('均 5 层，v3 b34',f'均 {floor} 层，v3 {origin}'),('第 2 批','第 '+str(3 if batch=='b13c' else 4)+' 批'),('CO-d9f19913、#67603c75','CO-e04a2afb、#f8a7cf9f')]:
                data=data.replace(a.encode(),b.encode())
        if n!='EXPERIMENT_CARD.md': (dest/n).write_bytes(data)
        else: card=data.decode()
    for n in ('production_wave.py','submit_wave.sh'):
        card=card.replace(sha(src/n),sha(dest/n))
    card=card.replace('2026-12-10T12:51:26-05:00',datetime.now(ZoneInfo('America/New_York')).isoformat(timespec='seconds'))
    (dest/'EXPERIMENT_CARD.md').write_text(card)
    (dest/'inputs.sha256').write_text(''.join(f'{sha(dest/n)}  {n}\n' for n in sorted(manifest)))
    (dest/'planned_keys.json').write_text(json.dumps(sorted(keys),indent=1)+'\n')
    for p in dest.glob('*.py'): compile(p.read_bytes(),str(p),'exec')
    for cmd in (['bash','-n','submit_wave.sh'],['sha256sum','--quiet','-c','inputs.sha256']): subprocess.run(cmd,cwd=dest,check=True)
    ns={}; exec((dest/'write_gate.py').read_text(),ns)
    ns['limits'](cap-4107,225,450000004107,11)
    for a, reason in [((cap-4106,225,500000000000,11),'byte cap'),((0,226,500000000000,11),'item cap'),((0,0,450000004106,11),'space floor')]:
        try: ns['limits'](*a)
        except ns['WriteStop'] as e: assert str(e)==reason
        else: raise AssertionError(reason)
    print(batch,40,cap,len(manifest),'hashes, syntax, caps and no prior key overlap OK')
