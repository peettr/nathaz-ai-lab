import csv, hashlib, json, math, statistics
from collections import Counter
from pathlib import Path

P = Path(__file__).resolve().parent
B = P.parent / 'b01_92a1b31b'
ROOT = '/groups/kareem/[用户]/L26_33_20261208'

def csvrows(p):
    with p.open(newline='') as f:
        return list(csv.DictReader(f))

G = {r['case']: r for r in csvrows(B / 'framework_timing.csv')}
old = {r['case']: r for r in csvrows(P / 'replan_frames.csv')}
log = P / '1897826_run.stdout'
assert hashlib.sha256(log.read_bytes()).hexdigest() == 'f22caf1d399528dfffd5a8c8578d985b191c5cc9983379c6df16b3e9b5d9f6e9'
events = [json.loads(s) for s in log.read_text().splitlines() if s.startswith('{')]
end = events[-1]
assert end['stage'] == 'end' and end['written'] == 40 and end['failed'] == 0
writes = [r for r in events if r['stage']=='written']
assert len({(r['case'],r['kind'],r['index']) for r in writes}) == 40
b01 = {'F125': ((134.95,10.69),1497.23,(10,10)), 'F234': ((1083.05,84.90),6858.75,(6,3))}
refs = {k: v[0] for k,v in b01.items()}
over = {k: max(0,v[1]-sum(s*n for s,n in zip(v[0],v[2]))) for k,v in b01.items()}
for k in ('F111','F099'):
    parts = [[r['seconds'] for r in writes if r['case']==k and r['kind']==kind] for kind in ('WIND','EQ')]
    assert list(map(len,parts)) == [10,10]
    refs[k] = tuple(map(statistics.mean,parts))
    over[k] = next(r['wall_s'] for r in events if r['stage']=='geometry_end' and r['case']==k)-sum(map(sum,parts))

def floors(k): return int(G[k]['floors'])

def interp(n, pairs):
    if n<=pairs[0][0]: return pairs[0][1]
    for (lo,a),(hi,b) in zip(pairs,pairs[1:]):
        if n<=hi: return a+(b-a)*(n-lo)/(hi-lo)
    return pairs[-1][1]

# Preserve the old geometry/DOF model; apply a layer-wise correction measured
# against it. b01 was already calibrated in the old model (ratio 1 at both anchors).
rate = []
for i,field in enumerate(('wind_s','eq_s')):
    rate.append(sorted((floors(k), refs[k][i]/float(old[k][field]) if k not in b01 else 1.) for k in refs))
rows=[]
for k,r in old.items():
    if k in ('F111','F099'): continue
    n,w,e=floors(k),int(r['wind']),int(r['eq'])
    ws,es=(refs[k] if k in refs else tuple(float(r[f])*interp(n,rate[i]) for i,f in enumerate(('wind_s','eq_s'))))
    overhead=over[k] if k in over else interp(n,sorted((floors(c),v) for c,v in over.items()))
    h=(w*ws+e*es+overhead)/3600
    rows.append(dict(case=k,floors=n,tier=r['tier'],wind=w,eq=e,wind_s=round(ws,4),eq_s=round(es,4),overhead_s=round(overhead,4),estimated_core_h=h,margin_core_h=h*1.15,estimated_write_bytes=int(r['expected_bytes']),all500_allfallback_upper_bytes=int(r['worst_bytes'])))
assert len(rows)==237 and sum(r['wind'] for r in rows)==2360 and sum(r['eq'] for r in rows)==2370
assert max(r['margin_core_h'] for r in rows)<=11.5

batches=[]
for tier in ('L','M','S'):
    bins=[]
    for r in sorted((r for r in rows if r['tier']==tier),key=lambda r:(-r['margin_core_h'],r['case'])):
        fit=next((b for b in bins if sum(x['margin_core_h'] for x in b)+r['margin_core_h']<=11.5 and sum(x['estimated_write_bytes'] for x in b)+r['estimated_write_bytes']<=2_300_000_000),None)
        if fit is None: fit=[]; bins.append(fit)
        fit.append(r)
    for b in bins:
        h=sum(x['estimated_core_h'] for x in b)
        write=sum(x['estimated_write_bytes'] for x in b)
        name=f'b{len(batches)+3:02d}'
        wall=math.ceil((h*1.15+0.5)*4)/4
        batches.append(dict(batch=name,wave=len(batches)//4+1,tier=tier,cases=' '.join(x['case'] for x in b),floors=' '.join(str(x['floors']) for x in b),wind=sum(x['wind'] for x in b),eq=sum(x['eq'] for x in b),estimated_core_h=round(h,4),margin_core_h=round(h*1.15,4),app_timeout_s=round((wall-.5)*3600),wall_h=wall,estimated_write_bytes=write,proposed_hard_cap_bytes=math.ceil(write*1.4/1e6)*1_000_000,proposed_item_cap=50+4*sum(x['wind']+x['eq'] for x in b)+12*len(b),all500_allfallback_upper_bytes=sum(x['all500_allfallback_upper_bytes'] for x in b),root=f'{ROOT}/{name}_0ee2d48a',launch_status='pending_dual_receipts_and_live_gates'))
assert Counter(c for b in batches for c in b['cases'].split())==Counter(r['case'] for r in rows)
assert all(0<b['wall_h']<=12 and b['proposed_hard_cap_bytes']<=3_200_000_000 for b in batches)
assert max(Counter(r['wave'] for r in batches).values())<=4
# Conservative reservation screen; this is not an assertion of prior actual use.
prior=295.25
for b in batches:
    prior+=b['wall_h']
    b['cumulative_reserved_core_h']=prior
    b['reserve_screen']='within_650' if prior<=650 else 'hold_above_650_until_reconciled'
for name,data in [('replan_frames_v2_0ee2d48a.csv',rows),('replan_batches_v2_0ee2d48a.csv',batches)]:
    with (P/name).open('x',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=data[0]); writer.writeheader(); writer.writerows(data)
print('anchor',refs,'overhead_s',over,'ratio',rate)
print('totals',len(batches),sum(r['estimated_core_h'] for r in batches),sum(r['margin_core_h'] for r in batches),sum(r['wall_h'] for r in batches),prior,sum(r['estimated_write_bytes'] for r in batches),sum(r['proposed_hard_cap_bytes'] for r in batches))
for r in batches[:4]: print(r)
print('holds',[r['batch'] for r in batches if r['reserve_screen'].startswith('hold')])
