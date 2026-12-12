from pathlib import Path
from collections import defaultdict,Counter
from math import hypot,sqrt,isfinite
import csv,gzip,json,itertools
D=Path(__file__).resolve().parent;P=D.parent/'p2_gust';E=D.parents[3]/'22_Lab/06_Logs/e_terrain'
def rows(p):
 with (gzip.open(p,'rt') if p.suffix=='.gz' else open(p)) as f:yield from csv.DictReader(f)
z={}
for q,file in [('E',E/'stations_frozen.csv'),('P',P/'stations_p2_frozen.csv')]:
 for a in rows(file):z[q,a['station']]=float(a['elevation_m'])
assert len(z)==49
A=defaultdict(lambda:[0.]*8)
def add(q,m,s,h,i,f,o):
 assert isfinite(f+o) and i in ('00','12') and h in ('24','30','36','42','48')
 v=(1,f,o,f*f,o*o,f*o,abs(f-o),(f-o)**2)
 for cycle in (['both','00Z'] if i=='00' else ['both']):
  a=A[q,cycle,m,h,s]
  for j,x in enumerate(v):a[j]+=x
M=json.load(open(E/'v2/metrics_v2.json'));seen=set();strong=0
for a in rows(E/'v2/paired_main_v2_raw.csv'):
 if a['period']!='test':continue
 s=a['station'];t=a['valid_utc'];assert '2024-01'<=t<'2024-04' and (s,t) not in seen and a['obs_bins']=='6' and a['lead_h']=='24' and a['source']=='FOUR_v200_GFS';seen.add((s,t));o=float(a['obs_ms']);strong+=o>=float(a['p90'])
 for m,k in zip(['bilinear','windninja','mos','windninja_mos'],['bilinear_ms','wn_ms','mos_ms','wn_mos_ms']):
  if not a[k] or a[k].lower()=='nan':assert m=='windninja_mos' and s=='GOS' and t.startswith('2024-03-17 00');continue
  add('E12',m,s,'24',a['init_utc'][11:13],float(a[k]),o)
assert len(seen)==2131 and strong==207
ref={};C=Counter();B=json.load(open(P/'score_p2/metrics_p2.json'))
for file in ['predictions_p2','m5_predictions']:
 for a in rows(P/'score_p2'/(file+'.csv.gz')):
  k=(a.get('source','GFS'),a['station'],a['init_utc'],a['lead_h']);assert k not in ref;ref[k]=float(a.get('u',a.get('R')))
print('test keys',len(ref))
def key(a):return a['station'],a['init_utc'],a['lead_h']
for (s,t,h),g in itertools.groupby(rows(P/'pairs_p2.csv.gz'),key):
 d={a['source']:a for a in g};assert len(d)==4;b=d['GFS'];season=b['season'];i=t[11:13];assert b['valid_end_utc'][13:19]==':00:00'
 for m,a in d.items():
  k=m,s,t,h;tag=(season,i,m,h);C[tag,'base']+=1
  if a['obs_6x10min_complete']!='1' or not a['obs_mean_ms']:continue
  C[tag,'obs']+=1
  if not a['fc_u10_ms'] or not a['fc_v10_ms']:continue
  C[tag,'uv']+=1
  if not (b['m5_v1_ms'] and b['m5_delta_z_m'] and (m=='GFS' or (b['fc_gust_ms'] and a['obs_gust_1s_ms']))):continue
  C[tag,'kept']+=1;f=hypot(float(a['fc_u10_ms']),float(a['fc_v10_ms']));o=float(a['obs_mean_ms']);add('P37_all3',m,s,h,i,f,o)
  if season=='3':
   assert abs(ref.pop(k)-f)<1e-9;add('P37_test',m,s,h,i,f,o)
assert not ref and sum(v for (k,j),v in C.items() if j=='base')==803344
for m,x in B['sources'].items():assert sum(v for ((q,i,n,h),j),v in C.items() if j=='kept' and n==m and q!='3')==x['sample']['train']
def score(v):
 n,f,o,x,y,p,e,w=v;u=sqrt(max(0,x/n-(f/n)**2));t=sqrt(max(0,y/n-(o/n)**2));bias=(f-o)/n;r=(p/n-f*o/n**2)/(u*t) if u*t else None;c=sqrt(max(0,w/n-bias*bias));assert r is None or abs(c*c-u*u-t*t+2*r*u*t)<1e-8
 return [int(n),e/n,bias,u/t if t else None,r,c,u,t]
def total(seq):return list(map(sum,zip(*seq)))
S=[];T=[];groups=defaultdict(dict)
for (q,i,m,h,s),v in sorted(A.items()):
 l=z[q[0],s];b='low' if l<500 else 'mid' if l<=1500 else 'high';S.append([q,i,m,h,s,l,b,*score(v)])
 for band in (b,'all'):
  for lead in [h,'pool']:groups[q,i,m,lead,band].setdefault(s,[]).append(v)
for k,g in sorted(groups.items()):
 q,i,m,h,b=k;vv=[total(v) for v in g.values()];u=score(total(vv));cnt=sum(score(v)[1]>3 for v in vv);T.append([*k,*u,len(g),cnt,cnt/len(g)])
 if b=='all' and i=='both':
  if q=='E12':assert u[0]==2131-(m=='windninja_mos') and abs(u[1]-M['all'][m]['mae_ms'])<1e-9
  if q=='P37_test' and m=='GFS':
   x=B['M5']['pooled' if h=='pool' else h];assert u[0]==x['n'] and abs(u[1]-x['MAE']['R'])<1e-9
assert len(S)==2*(48+2*37*20)
def out(file,head,data):
 with open(D/file,'x') as f:w=csv.writer(f);w.writerow(head.split());w.writerows(data)
a='sample cycle model lead_h ';b=' N MAE MBE sd_ratio r cRMSE sd_F sd_O'
out('station.csv',a+'station elevation_m band'+b,S);out('terrain.csv',a+'band'+b+' stations gt3 fraction',T)
out('mask.csv','season cycle model lead_h base obs uv kept',[[*k,*[C[k,j] for j in ['base','obs','uv','kept']]] for k in sorted(set(k for k,j in C))]);print('verified',len(S),len(T))
