from pathlib import Path as P
import csv,hashlib,subprocess,difflib,datetime,ast
p=P(__file__).resolve().parent;s=p/'../b13d_ductility_c253f848';out=p/'packages_v5_16d815b7'
def sha(b):return hashlib.sha256(b).hexdigest()
def rows(f):return list(csv.DictReader(f.open()))
g={r['geometry_id']:r for r in rows(p/'../../geometry_manifest.csv') if r['family']=='frame'}
v=rows(p/'replan_batches_v5_16d815b7.csv');old=(set(g)-{r['case'] for r in rows(p/'replan_frames_v4_c253f848.csv')})|set('F050 F051 F196 F208 F107 F104'.split())
seen={(k,t,j) for k in old for t in ('WIND','EQ') for j in range(10)};assert len(seen)==820 and not old.intersection(r['case'] for r in v)
files={}
for l in (s/'inputs_c253f848.sha256').read_text().splitlines():
 h,n=l.split();n=P(n).name
 if n=='EXPERIMENT_CARD.md':continue
 files[n]=(s/n).read_bytes();assert sha(files[n])==h,n
orig=files['production_wave.py'];assert sha(orig)=='ac7e9a58714c7c63c0061c289d37fd5eedc0a3cade5e4d7bdb875640e35ba2ab'
assert files['geometry_manifest.csv']==(p/'../../geometry_manifest.csv').read_bytes()
for r in v[:4]:
 k=r['case'];root=r['root'];d=out/P(root).name
 assert g[k]['floor_count']==r['floors']=='6' and g[k]['split']==r['split']=='validation'
 assert {int(a['wind_index']) for a in rows(s/'wind_seeds.csv') if a['geometry_id']==k}==set(range(1,10))
 b=files.copy();a=orig.decode().splitlines(True);z=a.copy();z[182]='KEYS = '+repr({k:{t:tuple(range(10)) for t in ('WIND','EQ')}})+'\n';z[369]=z[369].replace('!=40','!=20');assert z[369].count('!=20')==2
 assert [i+1 for i,(x,y) in enumerate(zip(a,z)) if x!=y]==[183,370]
 keys={(f,t,j) for f,u in ast.literal_eval(z[182].split(' = ')[1]).items() for t,ii in u.items() for j in ii};assert len(keys)==20 and keys.isdisjoint(seen);seen.update(keys)
 b['production_wave.py']=''.join(z).encode();diff=''.join(difflib.unified_diff(a,z,'ac7e9a58',k));z[182]=a[182];z[369]=a[369];assert sha(''.join(z).encode())==sha(orig)
 b['submit_wave.sh']=b['submit_wave.sh'].decode().replace('L2633B13DDuctility','L2633'+k).replace('07:30:00','01:30:00').replace('25200 bash','2901 bash').replace('244000000','100000000').replace('/groups/kareem/[用户]/L26_33_20261208/b13d_ductility_c253f848',root).replace('inputs_c253f848','inputs_v5').encode()
 for n in ['write_gate.py','preflight_46aa038f.py']:
  b[n]=b[n].decode().replace('244000000','100000000').replace('225,','125,').replace('226','126').replace("{'F050', 'F051'}",repr({k})).replace('450_000_000_000','455_000_000_000').replace('below 450','below 455').encode()
 for n,x in b.items():
  if n.endswith('.py'):compile(x,n,'exec')
 subprocess.run(['bash','-n'],input=b['submit_wave.sh'],check=True)
 card=f'''L26.33 v5 {k} validation 六层 #16d815b7
① 假设：在冻结校准与求解条件下本框架能交付10风10震的合格时程。
② 仅换框架与20键计数（#c5cacc81，183/370行，恢复后 {sha(orig)}）。F178 试点不合并。外围预检、写盘保护和限时按本根配额调整。
③ {d}/production_wave.py SHA256 {sha(b['production_wave.py'])}；production_tolerance_frozen.csv {sha(b['production_tolerance_frozen.csv'])}；全清单 inputs_v5.sha256。
④ {root}，run.stdout/run.stderr/run.exitcode；作业号待登记。CO-1eea5b57，long 1槽4G 2901秒/1.5h；500核时封顶；100000000 B/126项，交前470GB，低于455GB暂停、450GB停写。
⑤ {datetime.datetime.now().astimezone().isoformat()} 冻结，沿用 b13d：双模态、谱门、最多十系数、收敛中位延性[2,4]、NormDispIncr(1e-7,30)与原阶梯。WIND/EQ各0–9恰一次，100Hz峰差超过1%按条转500Hz；转存>5%、正式求解失败或非估时超时停报。终态待验，未提取。
''';b['EXPERIMENT_CARD.md']=card.encode();b['inputs_v5.sha256']=''.join(f'{sha(x)}  {n}\n' for n,x in sorted(b.items())).encode()
 d.mkdir(parents=True);(out/(k+'.diff')).write_text(diff)
 for n,x in b.items():(d/n).write_bytes(x)
 print(k,len(b),sum(map(len,b.values())),sha(b['production_wave.py']),sha(b['inputs_v5.sha256']))
print('unique',len(seen))
