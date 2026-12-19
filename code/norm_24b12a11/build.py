import sys,json,csv,hashlib,difflib,subprocess,time
from pathlib import Path as P
here=P(__file__).resolve().parent;src=here.parent/'bc_fe65b19d';cache=here.parent/'training/v2_1ba416ed/cache_bundle'
def sha(b):return hashlib.sha256(b).hexdigest()
def build(role):
 name=role+'_24b12a11';b=role=='b0';four=role=='four';hours={'one':6,'four':12,'b0':5}[role];d=here/name;d.mkdir()
 files={p.name:p.read_bytes() for p in src.glob('*.py')};files['dev.digest']=(src/'dev.digest').read_bytes();files['geometry_manifest.csv']=(src/'geometry_manifest.csv').read_bytes()
 prep=files['prepare.py'].decode();train=files['train.py'].decode();job=(src/'job.sh').read_text().replace('bc_fe65b19d',name).replace('L2633bc','L2633'+role).replace('05:00:00',f'{hours:02}:00:00').replace('17700s',str(hours*3600-300)+'s').replace('17500',str(hours*3600-500))
 if b:
  for f in ['train.py','modal.py','backbone.py']:del files[f]
  files['forcing.py']=(cache/'forcing.py').read_bytes();files['extra.json']=(here/'extra.json').read_bytes();files['dist.py']=(here/'dist.py').read_bytes()
  ids={r['frame'] for r in map(json.loads,(cache/'m1.jsonl').open()) if r['split']=='train'};more={f.split('_')[0] for v in json.loads(files['extra.json']).values() for f in v['valid']};assert len(ids)==27 and len(more)==26 and not ids&more
  lines=(cache/'geometry_manifest.csv').read_bytes().splitlines(keepends=True);geo=lines[:1]+[l for l in lines[1:] if l.decode().split(',')[0] in ids|more];assert len(geo)==54 and all(b',frame,train,' in l for l in geo[1:]);files['geometry_manifest.csv']=b''.join(geo);files['data100.py']=files['data100.py'].replace(sha((src/'geometry_manifest.csv').read_bytes()).encode(),sha(files['geometry_manifest.csv']).encode());assert sha(files['geometry_manifest.csv']).encode() in files['data100.py']
  prep=prep[:prep.index('def prepare(')].replace('reference(ds,r)','reference(ds,r,load,geom)').replace('frame(ds.G[c])','frame(geom[c])').replace(';load=np.load(io.BytesIO(checked(ds.root/p.name,r[\'cache_sha256\'])),allow_pickle=False)','');assert 'ds.' not in prep
  files['mirror.py']=files['mirror.py'].replace(b"('step0',",b"('input_constants','step0',")
  job=job.replace('module load pytorch/2.9.1','module load python/3.12.15').replace('/software/p/pytorch/2.9.1/bin/python3','python3').replace('set -o pipefail','ln -s /groups/kareem/[用户]/L26_33_20261207/frame_b0_269a1fff/floor_loads.csv floor_loads.csv\nset -o pipefail').replace('train.py','dist.py')
  desc='B0误差随非线性档变化。\n② 12:43 EST已接收训练53框1060条；缓存1945113训练540条按类取物理量全元素RMS，地震广播前，风含均值。增量520条按原生荷载SHA核后降采样。linear.py不改，100Hz/60Hz CB，参考速度0.05。'
  gate='全键唯一齐全，逐条全层漂移相对L2、分别逐层去均值相对L2、相对原生逐层峰值误差中位数。震风分别按grade、μ左闭右开(4归3–4)、强档μ≥3优先否则α<0.5分组，报条数、中位和P90；未齐不判。'
 else:
  if four:prep=prep.replace("        if c!='F008':continue\n",'')
  prep=prep.replace('    data={}',"    constants=json.loads(Path(__file__).with_name('constants.json').read_text())['physical']\n    data={}").replace('n=len(g);a=groups',"x=x*np.float32((9.80665 if k=='EQ' else 1e5)/constants[k]);n=len(g);a=groups").replace("rms(x)*(9.80665 if k=='EQ' else 1e5)","rms(x)*constants[k]")
  train=train.replace('passed=(rel<=.1 and peak<=.05)','passed=((rel<=.1 and peak<=.05) if count==1 else rel<=.30)').replace('    with torch.no_grad():\n        for layer',"    if arm!='A':\n      with torch.no_grad():\n       for g,_,_,_,r in batch:\n        for layer").replace("emit('modes',**tag,layer", "emit('modes',**tag,frame=r['frame'],layer")
  jobs=[('A','EQ',5000),('A','WIND',5000),('B','EQ',1000),('B','WIND',400)] if four else [('A','WIND',5000),('B','WIND',2000),('A','EQ',5000),('B','EQ',3000),('C','WIND',2000)]
  train=train[:train.index('    jobs=')]+f'''    jobs={jobs!r};count={4 if four else 1};weights=[2,2,1,5] if count==4 else [1]*5;pending=[]
    assert set(data)=={{(c,k) for c in frames[:count] for k in ('EQ','WIND')}}
    for j,(a,k,steps) in enumerate(jobs):
        left=deadline-now();limit=now()+left*weights[j]/sum(weights[j:]) if count==4 else deadline
        if left<=60 or not fit(data,a,k,count,device,limit,steps):pending.append(jobs[j])
    if pending:emit('incomplete',pending=pending);sys.exit(42)
    emit('finished',complete=True)
''';files['train.py']=train.encode()
  desc='输入RMS归一化能改善训练内拟合。\n② 唯一模型输入变化：按1945113训练缓存震风各270条全元素物理RMS相除，不去均值。原输出尺度切换、损失、种子263301、AdamW余弦0.003→0.00003不变。第0条，'+('F008/F023/F073/F119 四框，按原权重2:2:1:5分配剩余时长' if four else 'F008 单框')+str(jobs)+'。每600秒及段末同步，B/C逐框两层各32频率阻尼和线性前5阶。'
  gate='末步漂移原时程相对L2四框中位≤0.30，单框≤0.10且逐层相对原生峰值误差中位≤5%；风另报去均值。未跑足不判。'
 files['prepare.py']=prep.encode();files['job.sh']=job.encode();files['changes.diff']=''.join(''.join(difflib.unified_diff((src/f).read_text().splitlines(True),v.decode().splitlines(True),fromfile='bc/'+f,tofile=name+'/'+f)) for f,v in files.items() if (src/f).exists()).encode()
 for f,v in files.items():
  if f.endswith('.py'):compile(v,f,'exec')
  (d/f).write_bytes(v)
 subprocess.run(['bash','-n',d/'job.sh'],check=True);print(name,len(files),sum(map(len,files.values())))
 (here/(role+'.card')).write_text('L26.33 #24b12a11\n① '+desc+'\n③ 06_Logs/L26.33/norm_24b12a11/'+name+'/config.sha256 SHA256 @SHA@\n④ 待交 /groups/kareem/[用户]/L26_33_20261208/'+name+'/progress.jsonl，run.stdout，run.exitcode；单核'+str(hours)+'h。\n⑤ '+time.strftime('%F %T %Z')+' 写定。'+gate+'\n')
for role in ('b0','one','four'):build(role)
