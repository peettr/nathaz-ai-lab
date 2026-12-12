import csv,json,math,statistics as st
from collections import defaultdict
from pathlib import Path
P=Path(__file__).resolve().parent
B=P.parent/'b01_92a1b31b'
G={r['case']:r for r in csv.DictReader((B/'framework_timing.csv').open())}
D=defaultdict(lambda:defaultdict(list)); wall={}; nphase={}
for l in (B/'pilot_timing.jsonl').open():
    r=json.loads(l); c=r['case']
    if r['stage']=='written': D[c][r['kind']].append(r['seconds'])
    if r['stage']=='geometry_end': wall[c]=r['wall_s']
over=st.median(wall[c]-sum(map(sum,D[c].values())) for c in wall)
refs={c:(st.mean(t['WIND']),st.mean(t['EQ']) if t['EQ'] else 32.76) for c,t in D.items() if len(t['WIND'])>=5}
refs.update(F125=(134.95,10.69),F234=(1083.05,84.90))
def size(c): return tuple(int(G[c][k]) for k in ('floors','free_dofs'))
def estimate(c):
    if c in refs: return refs[c]
    f,d=size(c)
    near=sorted(refs,key=lambda k:(abs(math.log(d/size(k)[1]))+.4*abs(math.log(f/size(k)[0])),k))[:3]
    return tuple(st.median(refs[k][i]*(d/size(k)[1])**.8 for k in near) for i in (0,1))
rows=[]
for c,r in G.items():
    if c=='F125': continue
    w,e=int(r['wind']),int(r['eq']); ws,es=estimate(c)
    h=(w*ws+e*es+over)/3600
    raw,raw_hi=map(lambda k:int(r[k]),('raw100','raw500'))
    # 5% stored at full response rate; 15% of each load class with fallback RHS retained.
    expected=math.ceil(raw*1.014+.05*(raw_hi-raw)+.15*32*(w*300000+e*20000)+8192*(w+e)+131072)
    all500=raw_hi+4*32*(w*300000+e*20000)+8192*(w+e)+131072
    rows.append(dict(case=c,tier=r['tier'],wind=w,eq=e,wind_s=round(ws,2),eq_s=round(es,2),estimated_h=h,guarded_h=h*1.25,expected_bytes=expected,worst_bytes=all500))
assert len(rows)==239 and sum(x['wind'] for x in rows)==2380 and sum(x['eq'] for x in rows)==2390
batches=[]
for tier in ('L','M','S'):
    bins=[]
    for r in sorted((x for x in rows if x['tier']==tier),key=lambda x:(-x['guarded_h'],x['case'])):
        if r['guarded_h']>11.5: raise ValueError(f'partition by load keys: {r}')
        pool=next((b for b in bins if sum(x['guarded_h'] for x in b)+r['guarded_h']<=11.5 and sum(x['expected_bytes'] for x in b)+r['expected_bytes']<=2_300_000_000),None)
        if pool is None: pool=[]; bins.append(pool)
        pool.append(r)
    for items in bins:
        gh=sum(x['guarded_h'] for x in items); e=sum(x['expected_bytes'] for x in items)
        batches.append(dict(batch=f'b{len(batches)+2:02d}',tier=tier,cases=' '.join(x['case'] for x in items),wind=sum(x['wind'] for x in items),eq=sum(x['eq'] for x in items),estimated_core_h=round(sum(x['estimated_h'] for x in items),4),wall_h=math.ceil((gh+.5)*4)/4,estimated_write_bytes=e,proposed_hard_cap_bytes=min(3_200_000_000,math.ceil(e*1.4/1e6)*1_000_000),all500_allfallback_upper_bytes=sum(x['worst_bytes'] for x in items)))
prior=283.25 # conservative commitments: 267.25 history + 6 b01 + 10 sensitivity
reserved=prior
for r in batches:
    ok=reserved+r['wall_h']<=650
    r['reserve_status']='within_conservative_reserve' if ok else 'hold_outside_reserve'
    if ok: reserved+=r['wall_h']
    r['launch_status']='hold_tolerance_and_per_root_approvals'
assert sorted(c for r in batches for c in r['cases'].split())==sorted(r['case'] for r in rows)
for name,data in [('replan_frames.csv',rows),('replan_batches.csv',batches)]:
    with (P/name).open('x',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=data[0]); writer.writeheader(); writer.writerows(data)
print('overhead_s',over,'refs',refs)
print('batches',len(batches),'estimate_h',sum(r['estimated_core_h'] for r in batches),'reserve_h',sum(r['wall_h'] for r in batches),'reserved_total',reserved,'out',[r['batch'] for r in batches if r['reserve_status']=='hold_outside_reserve'],'write_bytes',sum(r['estimated_write_bytes'] for r in batches),'caps',sum(r['proposed_hard_cap_bytes'] for r in batches))
print('first',batches[0])
