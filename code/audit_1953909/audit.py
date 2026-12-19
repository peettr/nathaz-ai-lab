from pathlib import Path as P
import gzip,json,csv,sys,re,math
sys.path.insert(0,'raw');from collect import stats
rows=[]
for d in sorted(P('raw').glob('*/metrics.json')):
 m=json.loads(d.read_text());a=d.parent; k=m['variant'];s=gzip.open(a/'pimpleFoam.log.gz','rt',errors='replace').read(); assert 'Mesh OK' in gzip.open(a/'checkMesh.log.gz','rt').read()
 print(a,(a/'status').read_text().strip(),s.count('ExecutionTime ='),s.count('Time = '),s[-85:].strip())
 if a.name.startswith('test'):continue
 v=stats(s,m['n'],m['wall'],4 if k in ['P','O'] else 2)
 for f in ('t','steps','Co','p','dr','p_iters','p_last'):
  if f in m: assert math.isclose(v[f],m[f])
 v['core_s']=m['solver']*m['n']/v['steps']; del v['hours']; v['dr_pct']=100*v.pop('dr');v.update(source='CRC 1953909 '+a.name,rc=m['status']); rows.append(v);print(v)
with P('comparison.csv').open('x') as f:
 w=csv.DictWriter(f,['source','rc']+[i for i in rows[0] if i not in ('source','rc')]);w.writeheader();w.writerows(rows)
print(P('comparison.csv').resolve(),len(rows),sum(x['passed'] for x in rows))
