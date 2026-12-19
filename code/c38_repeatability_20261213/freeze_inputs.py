from pathlib import Path
import hashlib,tarfile,difflib,csv,sys
R=Path(__file__).resolve().parent
T=Path.home()/'luw_tmp/c38_d846acd1'
sha=lambda b:hashlib.sha256(b).hexdigest()
rows=[]; sizes={}
for line,n in zip((R/'seed_verified.log').read_text().splitlines()[:4],['A_dx2','D','BG_1H','BG_3H'],strict=True):
 c,p,h,_=line.split();p=Path(p).resolve();assert sha(p.read_bytes())==h;sizes[h]=p.stat().st_size
 with tarfile.open(p) as t,tarfile.open(fileobj=t.extractfile('payload/'+n+'.tar.gz')) as v:
  member,=[x for x in v.getnames() if x.endswith('conf.luwpf')];base=v.extractfile(member).read()
 for rep in range(1,6):
  tag=f'{c}_rep{rep}';d=T/(tag+'.luwpf');b=d.read_bytes();seed=100+rep
  assert b==base+f'vk_inlet_seed = {seed}\n'.encode() and b.count(b'vk_inlet_seed')==1
  diff=(R/(tag+'.diff')).read_bytes();assert diff==b''.join(difflib.diff_bytes(difflib.unified_diff,base.splitlines(True),b.splitlines(True),b'published',tag.encode()))
  rows.append([tag,seed,p,h,member,sha(base),d,sha(b),sha(diff)])
assert len(rows)==len(set(x[0] for x in rows))==20 and len(sizes)==4
print('verified',len(rows),'unique payload bytes',sum(sizes.values()),file=sys.stderr)
w=csv.writer(sys.stdout);w.writerow('tag seed payload payload_sha256 member original_sha256 deck deck_sha256 diff_sha256'.split());w.writerows(rows)
