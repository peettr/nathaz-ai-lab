import argparse,csv,hashlib,math,shutil,subprocess,sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

P=Path(__file__).resolve().parent
SRC=P/'b02_package_e47c3232'

def replace_once(s,old,new):
    assert s.count(old)==1,old
    return s.replace(old,new,1)

def digest(p): return hashlib.sha256(p.read_bytes()).hexdigest()

def render(r,target,byte_cap,item_cap):
    cases=r['cases'].split()
    assert len(set(cases))==len(cases) and not {'F125','F111','F099'}.intersection(cases)
    wind_only_skip={'F234'}.intersection(cases)
    assert int(r['wind'])==10*(len(cases)-len(wind_only_skip)) and int(r['eq'])==10*len(cases)
    total=int(r['wind'])+int(r['eq'])
    app=int(r['app_timeout_s']); wall=round(float(r['wall_h'])*3600)
    assert app+1800<=wall<=43200 and 0<byte_cap<=3_200_000_000 and item_cap>0
    target.mkdir()
    manifest={line.split()[1]:line.split()[0] for line in (SRC/'inputs.sha256').read_text().splitlines()}
    excluded={'EXPERIMENT_CARD.md','production_b02.py','submit_b02.sh','preflight.py','write_gate.py'}
    for name,h in manifest.items():
        if name!='EXPERIMENT_CARD.md': assert digest(SRC/name)==h,name
        if name not in excluded: shutil.copyfile(SRC/name,target/name)
    changes={
        "plan=['F111','F099'];":f'plan={cases!r};',
        'len(set(plan))!=2 or len(geom)!=240':'len(set(plan))!=len(plan) or not set(plan)<=geom.keys() or len(geom)!=240',
        'for j in indices:\n                inventory()':f"if kind=='WIND' and case in {sorted(wind_only_skip)!r}: continue\n            for j in indices:\n                inventory()",
        "if failed*50>attempted: raise RuntimeError('production solve failure rate exceeds 2%') from exc\n                    continue":"raise RuntimeError('production stopped at first solve failure / exhausted fallback') from exc",
        'written-before==(9 if continuation else 20)':f'written-before==(10 if case in {sorted(wind_only_skip)!r} else 20)',
        'attempted!=40 or written!=40':f'attempted!={total} or written!={total}',
        'or loader_seen!={\'WIND\',\'EQ\'}:':"or loader_seen!={'WIND','EQ'} or complete!=len(plan):",
    }
    s=(SRC/'production_b02.py').read_text()
    for a,b in changes.items(): s=replace_once(s,a,b)
    (target/'production_wave.py').write_text(s)
    s=(SRC/'write_gate.py').read_text().replace('366_000_000',str(byte_cap)).replace('n+1>250',f'n+1>{item_cap}')
    (target/'write_gate.py').write_text(s)
    s=(SRC/'preflight.py').read_text().replace('production_b02','production_wave').replace("{'F111','F099'}",repr(set(cases))).replace('366_000_000',str(byte_cap)).replace(',249,',f',{item_cap-1},').replace(',250,',f',{item_cap},')
    # Match the exact 500 GB allocation gate, using the shared root filesystem only.
    s+="\nif os.statvfs(ROOT).f_bavail*os.statvfs(ROOT).f_frsize < 500_000_000_000:\n    raise WriteStop('job entry group free below 500 GB')\n"
    (target/'preflight.py').write_text(s)
    s=(SRC/'submit_b02.sh').read_text().replace('L2633MaxwellB02',f'L2633Maxwell{r["batch"].upper()}').replace('h_rt=12:00:00',f'h_rt={wall//3600:02d}:{wall%3600//60:02d}:00').replace('/groups/kareem/[用户]/L26_33_20261208/b02_d05560b7',r['root']).replace('366000000',str(byte_cap)).replace('timeout 41400',f'timeout {app}').replace('production_b02.py','production_wave.py')
    (target/'submit_wave.sh').write_text(s)
    subprocess.run(['bash','-n',str(target/'submit_wave.sh')],check=True)
    for f in target.glob('*.py'): compile(f.read_bytes(),str(f),'exec')
    ns={}; exec(compile((target/'write_gate.py').read_bytes(),'write_gate.py','exec'),ns)
    w=ns['limits']; w(byte_cap-4107,item_cap-1,450_000_004_107,11)
    for args,msg in [((byte_cap-4106,item_cap-1,500_000_000_000,11),'byte cap'),((0,item_cap,500_000_000_000,11),'item cap'),((0,0,450_000_004_106,11),'space floor')]:
        try: w(*args)
        except ns['WriteStop'] as exc: assert str(exc)==msg
        else: raise AssertionError(msg)

ap=argparse.ArgumentParser()
ap.add_argument('dest',type=Path)
args=ap.parse_args()
with (P/'replan_batches_v2_0ee2d48a.csv').open() as f:
    rows=[r for r in csv.DictReader(f) if r['wave']=='1']
args.dest.mkdir()
for r in rows:
    render(r,args.dest/r['batch'],int(r['proposed_hard_cap_bytes']),int(r['proposed_item_cap']))
    print(r['batch'],'syntax, frozen-source hashes, plan counts and three gate boundary fixtures passed; candidate only, no submission')
