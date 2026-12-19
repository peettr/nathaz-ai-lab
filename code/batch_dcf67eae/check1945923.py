from pathlib import Path as P
import csv,json,hashlib,math
src=P('live/w9_b034_dcf67eae'); ps=P('psd_f00ab378'); sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
for l in (ps/'source.sha256').read_text().splitlines():
 h,n=l.split();assert sha(src/n)==h
read=lambda f:list(csv.DictReader(open(f)))
plan=(ps/'cases.txt').read_text().splitlines(); assert len(set(plan))==len(plan)==74
geom={r['geometry_id']:r for r in read(src/'geometry_manifest.csv')};bands=[{k:float(v) for k,v in r.items()} for r in read(src/'production_tolerance_frozen.csv')];assert len(bands)==7
seeds={(r['geometry_id'],int(r['wind_index'])):int(r['seed']) for r in read(src/'wind_seeds.csv')}
a=list(map(json.loads,open('psd1945923.jsonl')));assert len(a)==741 and a[-1]==dict(stage='done',count=74,excluded=['F083'])
cells=[]; summary=[]
for i,c in enumerate(plan):
 s=a[i*10:i*10+9];g=a[i*10+9];n=int(geom[c]['floor_count']);assert geom[c]['split']=='train' and g['stage']=='spectrum_gate' and g['passed'] is True and g['bands']==bands
 for j,r in enumerate(s,1):assert r['stage']=='spectrum_sample' and r['index']==j and r['seed']==seeds[c,j]==g['seeds'][j-1]
 for r in s+[g]:assert r['case']==c and len(r['by_band_floor'])==7 and all(len(x)==n for x in r['by_band_floor'])
 for b,d in enumerate(bands):
  for f in range(n):
   x=g['by_band_floor'][b][f];y=math.fsum(r['by_band_floor'][b][f] for r in s)/9
   assert math.isclose(x,y,rel_tol=1e-13) and d['lower']<=x<=d['upper']
   cells.append([1945923,c,d['lo_hz'],d['hi_hz'],f+1,x,d['lower'],d['upper'],min(x-d['lower'],d['upper']-x),'PASS'])
 summary.append([1945923,c,n,7*n,'PASS',json.dumps(g['by_band_floor'])])
rows=read('merge_candidate_f00ab378.csv');assert len(rows)==32 and [c for r in rows for c in r['pending_before_gate'].split(',')]==plan
wall={r['root']:r for r in read('wall_fixed8.csv')}; merged=[]
for i,r in enumerate(rows,36):
 root=r['root'];w=wall[root];assert root==f'w9_b{i:03}_dcf67eae' and w['seconds']==r['max_seconds'] and w['cap_B']==r['max_bytes'] and [c for c in w['cases'].split(',') if c not in ('F122','F145')]==r['pending_before_gate'].split(',')
 merged.append([1945923,root,w['cases'],r['pending_before_gate'],'F122:single 1945796;F145:single 1945808' if i==36 else '',w['seconds'],w['cap_B']])
print(len(summary),len(cells),min(cells,key=lambda a:a[-2]),len(merged),len(plan)*20,sum(int(r[-1]) for r in merged))
for name,head,data in [('cells1945923','source case lo hi floor ratio lower upper margin verdict',cells),('frames1945923','source case floors cells verdict ratio_by_band_floor',summary),('merged_f00ab378','source root original cases removed_reason seconds cap_B',merged)]:
 p=P(name+'.csv')
 with p.open('x') as f:csv.writer(f).writerows([head.split()]+data)
 print(p,sha(p),len(read(p)))
