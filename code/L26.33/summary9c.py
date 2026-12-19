import csv,collections,hashlib,sys
from pathlib import Path
p=Path('verifiedCache9c.csv');assert hashlib.sha256(p.read_bytes()).hexdigest()==sys.argv[1]
rows=list(csv.DictReader(p.open()));plan=list(csv.DictReader(open('freeze9c.csv')));assert len(rows)==len(plan)==1790
g=collections.defaultdict(list)
for a,b in zip(rows,plan):
 assert all(a[k]==v for k,v in b.items()) and a['status']=='PASS' and len(a['cache_sha'])==64 and a['cache_root']==('cache_1ba416ed' if b['plan']=='readonly' else 'eqcache_9c090377');g[a['split'],a['frame']].append(a)
assert len(g)==179 and all(sorted(int(r['index']) for r in v)==list(range(10)) for v in g.values())
print(collections.Counter((r['split'],r['cache_root']) for r in rows),collections.Counter(k[0] for k in g))
with open('frames179_9c.csv','x') as f:
 w=csv.writer(f);w.writerow(['split','frame','pass_count','cache_sources']+['response_source_EQ%02d'%i for i in range(10)])
 for k,v in sorted(g.items()):w.writerow([*k,len(v),';'.join(sorted({r['cache_root'] for r in v})),*[r['producer'] for r in sorted(v,key=lambda r:int(r['index']))]])
