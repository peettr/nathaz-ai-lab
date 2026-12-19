from pathlib import Path as P
import csv,gzip,json,statistics as s,re,math
rows=[]
for k,n in zip(['C','C4','P8','I','L'],[2,4,8,2,2]):
 d=P('raw')/k; j=json.loads((d/'summary.json').read_text()); log=gzip.open(d/(j['solver']+'.log.gz'),'rt').read(); assert 'Mesh OK' in gzip.open(d/'checkMesh.log.gz','rt').read()
 co=list(map(float,re.findall('Courant Number .*?max: (\\S+)',log))); a=[x for x in log.split('\nTime = ')[1:] if 'ExecutionTime =' in x]; t=[float(x.split()[0].rstrip('s')) for x in a]; assert len(t)==j['step']; print(k,len(t),t[-1],co[0],next((i for i,x in enumerate(co,1) if not math.isfinite(x)),None))
 if k=='I':rows.append([1954072,k,j['status'],len(t),t[-1],'NaN','','','','timeout']);continue
 p=[re.findall('Solving for p, Initial residual = ([^,]+)',x) for x in a];assert all(len(x)==n for x in p); p=[float(x[0]) for x in p]; r=[c/(y-x) for c,x,y in zip(co[1:],[0]+t,t)]; dr=s.median(abs(y/x-1) for x,y in zip(r[49:],r[50:])); med=s.median(p[50:]);assert dr==j['dr'] and med==j['p'] and max(co)==j['Co']
 if j['status']==20:assert all(x>.5 for x in p[-20:])
 else:
  assert 'End' in a[-1] and not re.search('FOAM (WARNING|FATAL)',log); f=[list(map(float,x.replace('(',' ').replace(')',' ').split())) for x in (d/'forces/0/forces.dat').read_text().splitlines() if x.strip() and not x.startswith('#')];assert all(len(x)==13 and all(map(math.isfinite,x)) for x in f) and [x[0] for x in f if x[0]>0]==t
 cost=1.2*j['wall']*160/t[-1]/3600; ok=k!='L' and j['status']==0 and t[-1]>=5 and max(co)<=.8 and med<.1 and dr<.05 and cost<=40;assert ok==j['passed'];rows.append([1954072,k,j['status'],len(t),t[-1],max(co),med,100*dr,cost if ok else '',ok]);print(rows[-1])
with open('comparison.csv','x') as f:
 w=csv.writer(f);w.writerow('CRC_source,case,status,steps,t,Co_max,p1_median,dr_percent,G0_core_h_with_margin,pass'.split(','));w.writerows(rows)
print(P('comparison.csv').resolve(),6600*5/3600,36.4+6600*5/3600,16+18.67+1.77+6600*5/3600)