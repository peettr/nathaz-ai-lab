import csv,json,difflib,hashlib,time
from pathlib import Path as P
old=P('b0_24b12a11');new=P('b0v2_24b12a11')
def sha(b):return hashlib.sha256(b).hexdigest()
files={p.name:p.read_bytes() for p in old.iterdir() if p.suffix in ('.py','.csv')}
g={r['geometry_id']:int(r['floor_count']) for r in csv.DictReader(open(old/'geometry_manifest.csv')) if r['split']=='train'}
a=json.load(open('source_v2.json'));m={r['path']:r for r in json.load(open('trainmeta.v2'))};assert len(m)==540
for r in a:
 n=g[r['frame']];r['peak_native']=r['peak_native'][n:2*n];p=r['path']
 if p in m:
  assert all(m[p][k]==v for k,v in r.items());r['cache_sha256']=m.pop(p)['cache_sha256']
assert not m and len(a)==1060 and len(g)==53 and 'F083' not in g
files['allow.json']=json.dumps(a,allow_nan=False,sort_keys=True,separators=(',',':')).encode();wh=sha(files['allow.json'])
s=files['dist.py'].decode();s=s[:s.index('def run(')]+'''def run(cache):
 G=geometry();base=cache.parent;rows={};logs={};part=[]
 assert __debug__ and len(G)==53 and 'F083' not in G
 for r in json.loads(checked(root/'allow.json','DIGEST')):
  c,k,i=t=key(r);p=Path(r['path']);folder=p.parent
  assert r['split']==G[c]['split']=='train' and r['status']=='accepted' and t not in rows and folder.parent==base and p.name==f'{c}_{k}_{i:02d}.npy'
  if folder.name=='w9_b028_dcf67eae':part.append(c)
  if folder not in logs:
   dct={};logs[folder]=(r['log_sha256'],dct)
   for line in checked(folder/'run.stdout',r['log_sha256']).splitlines():
    if not line.startswith(b'{'):continue
    d=json.loads(line)
    if d.get('stage')=='load':dct.setdefault((d['case'],d['kind'],d['index']),[]).append(d['sha256'])
  digest,L=logs[folder];assert digest==r['log_sha256'] and L[t]==[r['load_sha256']]
  rows[t]=r
 assert len(part)==40 and set(part)=={'F001','F024'} and len(logs)==31 and set(rows)=={(c,k,i) for c in G for k in ('EQ','WIND') for i in range(10)}
 old=checked(base/'b0_24b12a11/progress.jsonl','b59f9eef30c27d7b66de22cb652b69218ba0c062b03c8da8c0b63a34a391850f')
 assert json.loads(old.splitlines()[0])['physical']=={'EQ':0.9300055457201973,'WIND':283.56119388985866}
 emit('start',keys=len(rows),logs=len(logs),b028=len(part),allow='DIGEST')
 if sys.argv[1]=='check':return
'''.replace('DIGEST',wh)+s[s.index(' wind=load_wind()'):s.index("if __name__")]+'''if __name__=='__main__' and sys.argv[1]!='imports':
 if not __debug__:raise RuntimeError('assertions required')
 run(Path(sys.argv[2]))
'''
s=s.replace("m.update(kind=k", "m.update(log_sha256=r['log_sha256'],kind=k")
files['dist.py']=s.encode();compile(s,'dist.py','exec')
job=(old/'job.sh').read_text().replace(old.name,new.name).replace('L2633b0','L2633b0v2').replace('05:00:00','04:55:00').replace('17700s','17400s').replace('"$cache" "$(cat "$root/dev.digest")" cpu 17500','run "$cache"').replace('test "$(cat "$cache/run.exitcode")" = 0','test -d "$cache/train"')
files['job.sh']=job.encode();files['changes.diff']=''.join(''.join(difflib.unified_diff((old/f).read_text().splitlines(True),files[f].decode().splitlines(True),str(old/f),str(new/f))) for f in ['dist.py','job.sh']).encode()
def manifest():return ''.join(f'{sha(b)}  {f}\n' for f,b in sorted(files.items())).encode()
files['config.sha256']=manifest();card=f'''L26.33 #24b12a11 L26.33-批-20261213-01（#fae47d37）
① B0误差分布随非线性分档变化。
② 唯一科学口径不变，修复整根退出码筛选，冻结12:43 EST已接收训练53框1060键。allow.json SHA256 {wh}；31根按日志、键、原生荷载、响应与几何SHA核，b028仅F001、F024各20，不读F083、在跑、验证或留出响应。缓存540条核SHA，520条节点再生核原生SHA。旧b0_24b12a11/progress.jsonl SHA256 b59f9eef30c27d7b66de22cb652b69218ba0c062b03c8da8c0b63a34a391850f 只读核RMS，B0用物理量。linear.py不变。
③ {new.absolute()}/config.sha256 SHA256 {sha(files['config.sha256'])}
④ CO-bbe97ed7 替代CO-1ab62186的B0，#dbf03a80，单核24G 04:55:00，scratch 4GB，50MB/64项。旧1946186脚本mtime 12:48:20.972927467 至退出标记12:48:37.978922071保守向上18秒，含新预留17718核秒≤18000，非调度实耗。仅一次，ID见rc-job。/groups/kareem/[用户]/L26_33_20261208/{new}/progress.jsonl、run.stdout、run.exitcode。
⑤ {time.strftime('%F %T %Z')} 全键唯一齐全，逐条全层漂移相对L2、分别逐层去均值相对L2、相对原生逐层峰值误差中位数、μ、α、分档。震风分别按grade、μ左闭右开(4归3–4)、强档μ≥3优先否则α<0.5分组，报条数、中位和P90；未齐不判，数据或科学异常停报。
''';files['EXPERIMENT_CARD.md']=card.encode();files['inputs.sha256']=manifest();print(wh,len(files),sum(map(len,files.values())));new.mkdir()
for f,b in files.items():(new/f).write_bytes(b)
