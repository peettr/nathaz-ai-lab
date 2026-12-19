import hashlib,json,math,pathlib
P=pathlib.Path
sha=lambda p:hashlib.sha256(P(p).read_bytes()).hexdigest()
rows=[r for r in map(json.loads,open('m1.jsonl')) if r['load_sha256']];a=json.load(open('audit.json'));d=json.load(open('dev.json'));assert len(rows)==len(a)==len(set(x[1] for x in a))==1036
v=[]
for r,(s,k,h,f,n) in zip(rows,a):
 p=P(s)/k;assert (s,k,h)==(r['split'],'%s_%s_%02d.npy'%(r['frame'],r['kind'],r['index']),r['load_sha256']) and p.stat().st_size==n and sha(p)==f
 if s in ('train','validation'):v.append(dict(r,cache_sha256=f))
assert len(v)==780 and v==d['rows'] and sum(x[-1] for x in a)==1837765176 and all(len(x)==3 and all(math.isfinite(i) and i>0 for i in x) for x in d['scales'].values())
print('OK',len(a),len(v),sha('dev.json'))