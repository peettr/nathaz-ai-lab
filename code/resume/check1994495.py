import tarfile,re,gzip,collections,pathlib
for f in ['run.started','read1_01.launcher.json','recovery.status.json','read1_01.status.json','read1_01.restart_control.json','archive.sha256']:
 print(f,pathlib.Path(f).read_text().strip())
d=collections.defaultdict(list); ts=[]; post=[]
with tarfile.open('read1.tar') as t:
 for m in t:
  if not m.isfile(): continue
  if 'postProcessing/' in m.name: post.append(m.name)
  a=re.search(r'processor(\d+)/([^/]+)/(.+)',m.name)
  if not a or not m.size: continue
  r,h,f=a.groups(); f=re.sub(r'\.gz$','',f); d[h+'/'+f].append(int(r))
  if f.endswith('functionObjectProperties'):
   b=t.extractfile(m).read(); b=gzip.decompress(b) if b.startswith(b'\x1f\x8b') else b
   ts.append(tuple(re.findall(rb'totalTime\s+([^;]+);',b)))
print('coverage',[(k,len(v),sorted(v)==list(range(48))) for k,v in d.items()][:40]);print('times',collections.Counter(ts));print('post',len(post),post[:10]);print('nominal',20/0.13459903841979137,'combined',1216358076+7353)
