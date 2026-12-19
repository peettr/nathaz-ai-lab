from pathlib import Path
import csv,math,collections,hashlib
p=Path(__file__).resolve().parent
def rows(f):return list(csv.DictReader((p/f).open()))
g={r['geometry_id']:r for r in rows('../../geometry_manifest.csv') if r['family']=='frame'}
s={r['band']:r for r in rows('v4_184x_分档统计.csv')}
old=rows('replan_batches_v4_c253f848_184x_1917.csv'); done={k for r in old if r['job_id'] for k in r['cases'].split()}
assert done==set('F050 F051 F196 F208 F107 F104'.split())
a=[r for r in rows('replan_frames_v4_c253f848.csv') if r['case'] not in done];order=['validation','iid_reference','geometry_holdout','train'];a.sort(key=lambda r:(order.index(g[r['case']]['split']),int(r['floors']),r['case']))
assert len(g)==240 and len(a)==len(set(r['case'] for r in a))==199
out=[]
for i,r in enumerate(a,1):
 k=r['case'];b=s[r['band']];m=float(b['mean_s']);t=math.ceil(max(1.5*m,1.2*float(b['max_s'])));w=math.ceil((t+1800)/900)/4
 assert w<=12 and g[k]['floor_count']==r['floors']
 out.append(dict(order=i,split=g[k]['split'],case=k,floors=r['floors'],band=r['band'],wind=10,eq=10,estimated_core_h=round(m/3600,6),app_timeout_s=t,wall_h=w,slots=1,estimated_write_B=int(r['write'])+2000000,cap_B=100000000 if i<=4 else 500000000,root='/groups/kareem/[用户]/L26_33_20261208/v5_'+k+'_16d815b7',source='geometry_manifest.csv;v4_184x_分档统计.csv',state='plan_only'))
assert [sum(r['split']==z for r in out) for z in order]==[19,18,29,133]
f=p/'replan_batches_v5_16d815b7.csv'
with f.open('x',newline='') as h:
 d=csv.DictWriter(h,fieldnames=out[0]);d.writeheader();d.writerows(out)
y=rows(f);print(f,hashlib.sha256(f.read_bytes()).hexdigest(),collections.Counter(r['split'] for r in y),len(y)*20,4800-len(y)*20,[(r['case'],r['app_timeout_s'],r['wall_h'],r['estimated_write_B']) for r in y[:4]], [166.5+sum(float(r['wall_h']) for r in y[:j]) for j in range(1,5)])
