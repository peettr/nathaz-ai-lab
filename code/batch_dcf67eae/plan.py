from pathlib import Path
import sys,runpy,contextlib,io,itertools,math,csv
sys.argv=['cost_model','..','F167','F168','F169','F170','F171']
with contextlib.redirect_stdout(io.StringIO()) as out: m=runpy.run_path('../lead_预算复核_20261213/cost_model.py')
print(out.getvalue().splitlines()[-1]);np=m['np'];v=m['v5'];a=v[15:];assert len(set(x['case'] for x in a))==184
for x in v[10:]:
 g=m['g'][x['case']];f,b=int(g['floor_count']),int(g['bay_count']);assert f==int(x['floors']);s=math.exp(np.dot(m['w'],[1,math.log(f),math.log(b+1)]))*np.exp(m['r']).mean();x.update(bays=b,seconds=s,h=s*10/3600*1.09,B=int(x['estimated_write_B']))
roots=[]
for k,t in itertools.groupby(a,key=lambda x:x['split']):
 l=list(t);short=[x for x in l if x['h']<=1];groups=[[x] for x in l if x['h']>1];print(k,len(l),len(short),sum(x['h'] for x in l))
 if short:
  bins=[[] for _ in range(len(short)//3)]
  for x in sorted(short,key=lambda x:-x['B']):min(bins,key=lambda z:(len(z),sum(y['B'] for y in z))).append(x)
  groups+=bins
 for z in groups:z.sort(key=lambda x:int(x['order']))
 roots+=sorted(groups,key=lambda z:int(z[0]['order']))
tot=wall=cap=count=0;rows=[];day=[]
for i,z in enumerate(roots,1):
 h=sum(x['h'] for x in z);B=sum(x['B'] for x in z);sec=math.ceil(h*5760+600);limit=f'{sec//3600:02}:{sec//60%60:02}:{sec%60:02}';mb=math.ceil((B*1.15+10000000)/1e7)*10;name=f'w9_b{i:03}_dcf67eae';assert sec<=43200 and mb<=500 and (3<=len(z)<=6 or len(z)==1 and h>1),(i,B,mb)
 d=tot<98
 if d:day.append([name,','.join(x['case'] for x in z),limit,mb*1000000,round(h,8)]);wall+=sec;cap+=mb;count+=len(z)
 for x in z:rows.append([name,x['split'],x['case'],x['floors'],x['bays'],x['seconds'],x['h'],1.6*x['h'],h,limit,mb*1000000,int(d),'cost_model.py + geometry_manifest.csv + replan_batches_v5_16d815b7.csv'])
 tot+=h
assert len(rows)==len(a)==len(set(x[2] for x in rows));print(len(roots),len(day),count,sum(x[-1] for x in day),wall/3600,cap,210.390555+wall/3600,tot,210.390555+tot,188.390555+tot+sum(x['h'] for x in v[10:15] if x['case']!='F168'));print(rows[:4]);print([(x['case'],x['h']) for x in v[10:15]])
for file,header,data in [('frames.csv','root split case floors bays wind_s predicted_core_h alert_h root_h h_rt cap_B day1 source',rows),('day1.csv','root cases h_rt cap_B predicted_core_h',day)]:
 with open(file,'x') as fp:csv.writer(fp).writerows([header.split()]+data)
 print(Path(file).resolve())
