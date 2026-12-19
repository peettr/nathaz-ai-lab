from pathlib import Path as P
import csv,json,hashlib,math
src=P('live/w9_b034_dcf67eae'); ps=P('psd_9f053d8d'); sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
for l in (ps/'source.sha256').read_text().splitlines():
 h,n=l.split();assert sha(src/n)==h
read=lambda f:list(csv.DictReader(open(f)))
plan=(ps/'cases.txt').read_text().splitlines(); assert len(set(plan))==len(plan)==33
geom={r['geometry_id']:r for r in read(src/'geometry_manifest.csv')};bands=[{k:float(v) for k,v in r.items()} for r in read(src/'production_tolerance_frozen.csv')];assert len(bands)==7
seeds={(r['geometry_id'],int(r['wind_index'])):int(r['seed']) for r in read(src/'wind_seeds.csv')}
a=list(map(json.loads,open('psd1945988_final.jsonl')));assert len(a)==331 and a[-1]==dict(stage='done',count=33,excluded=['F083'])
cells=[]; summary=[]
for i,c in enumerate(plan):
 s=a[i*10:i*10+9];g=a[i*10+9];n=int(geom[c]['floor_count']);assert geom[c]['split']=='train' and g['stage']=='spectrum_gate' and g['passed'] is True and g['bands']==bands
 for j,r in enumerate(s,1):assert r['stage']=='spectrum_sample' and r['index']==j and r['seed']==seeds[c,j]==g['seeds'][j-1]
 for r in s+[g]:assert r['case']==c and len(r['by_band_floor'])==7 and all(len(x)==n for x in r['by_band_floor'])
 for b,d in enumerate(bands):
  for f in range(n):
   x=g['by_band_floor'][b][f];y=math.fsum(r['by_band_floor'][b][f] for r in s)/9
   assert math.isclose(x,y,rel_tol=1e-13) and d['lower']<=x<=d['upper']
   cells.append([1945988,c,d['lo_hz'],d['hi_hz'],f+1,x,d['lower'],d['upper'],min(x-d['lower'],d['upper']-x),'PASS'])
 summary.append([1945988,c,n,7*n,'PASS',json.dumps(g['by_band_floor'])])
assert len(cells)==3360
for name,head,data in [("cells","job,case,lo_hz,hi_hz,floor,ratio,lower,upper,margin,status",cells),("frames","job,case,floors,cells,status,by_band_floor",summary)]:
 with open(name+"1945988.csv","x") as f:
  w=csv.writer(f);w.writerow(head.split(","));w.writerows(data)
print(len(summary),len(cells),min(cells,key=lambda a:a[-2]),sha(P("psd1945988_final.jsonl")))
