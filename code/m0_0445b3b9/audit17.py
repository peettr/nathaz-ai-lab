from pathlib import Path as P
import csv,json,hashlib,io,tarfile,math
sha=lambda x:hashlib.sha256(x).hexdigest()
def audit():
 b=b''.join(p.read_bytes() for p in sorted(P('private').glob('block*')));assert sha(b)=='df5eba06cf9e85c0d49d7cc213a4f794809e9fd551b899a15a9dbfbabfbd08fb'
 t=tarfile.open(fileobj=io.BytesIO(b));get=lambda f:t.extractfile(f).read();assert len(set(t.getnames()))==len(t.getnames())==3837
 assert sha(P('../verifiedCache9c.csv').read_bytes())=='edb5fa918c1442382fc0be425ce0403933143f83722ecb11752c0ce7b5fd398e'
 G={a['geometry_id']:a for a in csv.DictReader(open('allowed.csv'))};rows=[];logs={};files={}
 for a in csv.DictReader(open('../verifiedCache9c.csv')):
  c,i,p,s=a['frame'],int(a['index']),a['producer'],a['split'];n=int(G[c]['floor_count']);assert s==G[c]['split'] and a['status']=='PASS'
  if p not in logs:
   z=get(p+'/run.stdout');d={}
   for line in z.splitlines():
    if not line.startswith(b'{'):continue
    r=json.loads(line)
    if r.get('case') in G and r.get('kind')=='EQ' and r['stage'] in ('load','written'):
     key=r['case'],r['index'],r['stage'];assert key not in d;d[key]=r
   logs[p]=(sha(z),d)
  h,d=logs[p];assert h==a['log'] and d[c,i,'load']['sha256']==a['load'];r=d[c,i,'written'];k=f'{c}_EQ_{i:02d}.npy';assert r['output']==k and r['rate_hz']==float(a['hz'])
  f=p+'/'+k;cache=a['cache_root']+'/'+s+'/'+k;geo=p+'/'+c+'.json';pk=r['peak_native'][n:2*n];assert len(pk)==n and all(math.isfinite(x) and x>0 for x in pk)
  assert sha(get(f))==a['response'] and sha(get(cache))==a['cache_sha'];g=get(geo);assert json.loads(g)['geometry']==c
  for x in [f,cache,geo]:files[x]=t.getmember(x)
  rows.append(dict(frame=c,index=i,split=s,kind='EQ',path=f,cache=cache,geometry_sha256=sha(g),sha256=a['response'],cache_sha256=a['cache_sha'],mu=r['max_mu'],grade=r['nonlinearity'],peak_native=pk,hz=r['rate_hz'],load_sha256=a['load']))
 assert len(rows)==1790 and {(r['frame'],r['index']) for r in rows}=={(c,i) for c in G for i in range(10)}
 print('verified',len(rows),len(files),flush=True);return rows,t,files
if __name__=='__main__':
 rows,t,files=audit();json.dump(rows,open('private/rows.json','x'),allow_nan=False);print(sha(P('private/rows.json').read_bytes()))
