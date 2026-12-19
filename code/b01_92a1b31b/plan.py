import csv, json, math, statistics as st, sys
from collections import defaultdict
from pathlib import Path
P=Path(__file__).resolve().parent
S=P.parent/'maxwell_pilot_8883aac1'/'normdisp_971fa465'/'pilot'
sys.path.insert(0,str(S))
from instantiate_geometry_v2 import frame
from frame_linear_graph import build

def size(r):
    g=build(frame(r),1.)
    eq={g['aliases'].get((i,j),(i,j)) for i in g['xy'] for j in range(3)}
    return int(r['floor_count']),sum(i not in g['fixed'] for i,j in eq)

def raw(n,w,e,h): return (2*n+1)*4*(w*(600*h+1)+e*(40*h+1))
def write(name,rows):
    with (P/name).open('x',newline='') as f:
        out=csv.DictWriter(f,fieldnames=list(rows[0]));out.writeheader();out.writerows(rows)

geom={r['geometry_id']:size(r) for r in csv.DictReader((S/'geometry_manifest.csv').open()) if r['family']=='frame'}
t=defaultdict(lambda:defaultdict(list)); wall={}
for r in map(json.loads,(P/'pilot_timing.jsonl').read_text().splitlines()):
    c=r['case']
    if r['stage']=='written':t[c][r['kind']].append(r['seconds'])
    if r['stage']=='geometry_end':wall[c]=r['wall_s']
def tier(n,d): return 'S' if n<=8 and d<=150 else ('M' if n<=16 and d<=330 else 'L')
ref={c:(*geom[c],st.mean(t[c]['WIND']),st.mean(t[c]['EQ']) if t[c]['EQ'] else 32.76) for c in t}
overhead=st.mean(wall[c]-sum(t[c]['WIND'])-sum(t[c]['EQ']) for c in wall)
rows=[]
for c,(n,d) in geom.items():
    k=tier(n,d)
    near=sorted(ref,key=lambda x:(abs(math.log(d/ref[x][1]))+.4*abs(math.log(n/ref[x][0])),x))[:3]
    def est(i,prior):
        q=[ref[x][i]*(d/ref[x][1])**.8 for x in near]
        return st.median(q) if c not in ref else ref[c][i]
    # Reuse the same 10 winds across pilot/production for F234 only (4 old, 6 b01);
    # budget all 10 production EQ in a later batch, independent of the pilot 3 EQ.
    w,e=(0,10) if c=='F234' else (10,10)
    base=(w*est(2,433.78)+e*est(3,32.76)+overhead)/3600
    rows.append(dict(case=c,floors=n,free_dofs=d,tier=k,wind=w,eq=e,base_h=round(base,6),planning_h=round(base*1.2,6),raw100=raw(n,w,e,100),raw500=raw(n,w,e,500)))
by={x['case']:x for x in rows}
n=geom['F234'][0]; h=(6*ref['F234'][2]+3*32.76+overhead)/3600
first=[by['F125'],dict(case='F234:pilot-missing',tier=tier(*geom['F234']),wind=6,eq=3,planning_h=round(h*1.35,6),raw100=raw(n,6,3,100),raw500=raw(n,6,3,500))]
batches=[]
def batch(g,first=False):
    p=sum(x['planning_h'] for x in g)
    w=6 if first else min(12,max(1,math.ceil(p+.5)))
    lo=sum(x['raw100'] for x in g); hi=sum(x['raw500'] for x in g)
    batches.append(dict(batch=f'b{len(batches)+1:02}',cases=' '.join(x['case'] for x in g),tiers=' '.join(sorted({x['tier'] for x in g})),wind=sum(x['wind'] for x in g),eq=sum(x['eq'] for x in g),est_core_h=round(p,4),wall_h=w,app_h=w-.5,expected_response_bytes=round(lo*1.014),all500_response_bytes=hi,launch='request' if first else ('split_by_load_keys_if_needed' if p>11.5 else 'hold_for_b01_review')))
batch(first,True)
for k in ('S','M','L'):
    g=[]
    for x in sorted((x for x in rows if x['tier']==k and x['case']!='F125'),key=lambda x:(-x['planning_h'],x['case'])):
        if g and sum(y['planning_h'] for y in g)+x['planning_h']>10.5:batch(g);g=[]
        g.append(x)
    if g:batch(g)
assert len(rows)==240 and sum(x['eq'] for x in rows)==2400 and sum(x['wind'] for x in rows)+10==2400
assert sum(x['wind'] for x in batches)==2396 and sum(x['eq'] for x in batches)==2403
write('framework_timing.csv',rows);write('batch_plan.csv',batches)
print('pilot_overhead_mean_s',overhead,'pilot_ref',ref)
for k in ('S','M','L'):
    group=[x for x in rows if x['tier']==k]; print(k,len(group),sum(x['planning_h'] for x in group))
print('first',batches[0]); print('batches',len(batches),'estimated_h',sum(x['est_core_h'] for x in batches),'reserved_h',sum(x['wall_h'] for x in batches),'expected_response_B',sum(x['expected_response_bytes'] for x in batches),'all500_response_B',sum(x['all500_response_bytes'] for x in batches),'split_needed',[x['batch'] for x in batches if x['launch'].startswith('split')])
