import csv,sys,re,difflib,subprocess,datetime,hashlib
from pathlib import Path as P
folder,co,permit=sys.argv[1:]
src=P('bab86af8/batch_a4685c9d/w9_F164_F180_a4685c9d');base=P('bab86af8/eq_bab86af8/off.py');sha=lambda f:hashlib.sha256(f.read_bytes()).hexdigest()
assert sha(base)=='54a57f7fa049be726d11f935d3453ad775b21c2592c2916fbc6697a4c7f6e7b3'
rows=list(csv.DictReader(open('replan_batches_v5_16d815b7.csv')))[10:22]
assert [r['case'] for r in rows]=='F167 F168 F169 F170 F171 F173 F174 F175 F176 F181 F182 F183'.split()
for i,c in enumerate(['F164']+[r['case'] for r in rows]):
 diag=i==0; name=('diag_' if diag else 'w9_')+c+'_9aca5655';d=P(folder)/name;d.mkdir(parents=True);root='/groups/kareem/[用户]/L26_33_20261208/'+name
 wall=['00:18:00','04:00:00']+['06:00:00']*4+['08:00:00']*4+['02:00:00']*3;limit=960 if diag else int(wall[i][:2])*3600-300
 for line in (src/'inputs_v5.sha256').read_text().splitlines():
  h,n=line.split();f=src/n
  if n in ('EXPERIMENT_CARD.md','production_wave.py','driver.diff'):continue
  assert sha(f)==h,n
  if n not in ('submit_wave.sh','write_gate.py','preflight_46aa038f.py'):(d/n).write_bytes(f.read_bytes());continue
  s=f.read_text().replace(src.name,name).replace('L2633WF164_F180','L2633'+('D' if diag else 'W')+c).replace('06:00:00',wall[i]).replace('21300',str(limit)).replace("{'F180', 'F164'}",repr({c}))
  if diag:s=s.replace('250000000','100000000').replace('240000000','90000000').replace('252','64').replace('251','63')
  (d/n).write_text(s)
 keys={c:{'WIND':(1,) if diag else tuple(range(10)),'EQ':() if diag else tuple(range(10))}};total=1 if diag else 20
 orig=base.read_text();t=re.sub('^KEYS = .*$', 'KEYS = '+repr(keys),orig,flags=re.M).replace('attempted!=40 or written!=40',f'attempted!={total} or written!={total}')
 if diag:t=t.replace("loader_seen!={'WIND', 'EQ'}","loader_seen!={'WIND'}").replace("1e-9 if kind=='WIND'","1e-10 if kind=='WIND'");assert "1e-10 if kind=='WIND'" in t
 drv=d/'production_wave.py';drv.write_text(t);(d/'driver.diff').write_text(''.join(difflib.unified_diff(orig.splitlines(True),t.splitlines(True),'off.py','production_wave.py')))
 assert subprocess.check_output(['patch','--batch','--fuzz=0','-R','-s','-o','-',drv],input=(d/'driver.diff').read_bytes())==base.read_bytes()
 gate='WIND 1 NormDispIncr 1e-10与1943318同荷载1e-9对照，8层原步层间角绝对峰|a-b|/max(a,b)，双零为0，逐层≤0.1%释放20条，另报100Hz误差；缺项不判。不增生产条数。' if diag else '十风十震唯一且有限、谱门、双模态、中位延性[2,4]、原阶梯、风1e-9震1e-7，原峰核对，100Hz逐层差超1%存500Hz；不因单根多转存扣框架，累计>5%或正式求解失败停报。'
 (d/'EXPERIMENT_CARD.md').write_text(f'L26.33 #9aca5655 {c}\n① {c} '+('收紧容差后原峰稳定' if diag else '可交付完整风震响应')+f'\n② 相对{sha(base)}仅KEYS、末行核对及总数'+('、诊断风容差' if diag else '')+f'，见driver.diff。外围逐条同步日志。\n③ {drv.resolve()} {sha(drv)} inputs_v5.sha256\n④ {root} run.stdout/run.stderr/run.exitcode long 1核4G {wall[i]} 内限{limit}s {co} {permit} 序{i+1}，ID见滚动台账。\n⑤ {datetime.datetime.now().astimezone().isoformat()} 冻结：{gate}\n')
 (d/'inputs_v5.sha256').write_text(''.join(f'{sha(f)}  {f.name}\n' for f in sorted(d.iterdir())))
 subprocess.run(['bash','-n',d/'submit_wave.sh'],check=True)
 for f in d.glob('*.py'):compile(f.read_bytes(),str(f),'exec')
 assert sum(f.stat().st_size for f in d.iterdir())<10000000
 print(name,wall[i],limit,sha(drv)[:12])
