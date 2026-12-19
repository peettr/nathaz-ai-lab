import json,math,re,statistics,sys
from pathlib import Path
p=Path(sys.argv[1]); mode=sys.argv[2]
def rows(name,t0):
 rows=[]; co=None
 for line in (p/f'{name}.clock').read_text().splitlines():
  clock,msg=line.split(' ',1)
  if msg.startswith('Courant Number mean: '): co=float(msg.split('max:')[1])
  if msg.startswith('Time = '): rows.append([float(msg.split()[2]),None,co])
  if msg.startswith('ExecutionTime = '):
   assert rows and rows[-1][1] is None
   rows[-1][1]=float(clock)
 assert rows and all(r[1] is not None for r in rows) and re.search(r'^End\s*$',(p/f'{name}.log').read_text(),re.M)
 return [[i+1,t,t-(rows[i-1][0] if i else t0),c-(rows[i-1][1] if i else c),co] for i,(t,c,co) in enumerate(rows)]
def metrics(rs):
 assert rs and all(r[2]>0 and r[3]>0 for r in rs)
 return dict(steps=len(rs),mean_dt=statistics.mean(r[2] for r in rs),mean_wall_s=statistics.mean(r[3] for r in rs),max_Co=max(r[4] for r in rs if r[4] is not None),first_t=rs[0][1],last_t=rs[-1][1])
def audit(name):
 records=[l[6:] for l in (p/f'{name}.log').read_text().splitlines() if l.startswith('AUDIT ')]
 assert len(records)==1,records
 return json.loads(records[0])
a=rows('dmax',0); assert math.isclose(a[-1][1],2.05,abs_tol=1e-10)
base=metrics([r for r in a if 1.5<=r[1]<=2]); wall=audit('yplus'); assert math.isclose(wall['time'],2.05,abs_tol=1e-10)
res=dict(dmax_1_2=metrics([r for r in a if 1<=r[1]<=2]),dmax_1p5_2=base,yplus=wall)
if mode=='final':
 b=rows('dR',2.05); assert len(b)==300,len(b)
 dr=metrics(b[50:-1]); audit_result=audit('n11')
 written=(p/'dR_written_time.log').read_text().strip()
 assert audit_result['diskTime']==written and math.isclose(float(written),b[-1][1],rel_tol=0,abs_tol=1e-10)
 assert math.isclose(audit_result['time'],float(written),rel_tol=0,abs_tol=1e-12)
 dr.update(end_t=b[-1][1],total_steps=len(b),wall_ratio=dr['mean_wall_s']/base['mean_wall_s'])
 s=audit_result['strong_0p99']; audit_result['requested_pass']=bool(s['n'] and s['neq']==0 and audit_result['floorAll']['below']==0)
 s=audit_result['source_branch_0p01']; l=audit_result['floorLes']; audit_result['source_branch_pass']=bool(s['n'] and s['neq']==0 and l['n'] and l['below']==0)
 res.update(dR=dr,N11=audit_result)
(p/(mode+'.json')).write_text(json.dumps(res,indent=2,allow_nan=False)+'\n')
