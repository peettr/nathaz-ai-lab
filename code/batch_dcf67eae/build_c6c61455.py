import csv,sys,re,difflib,subprocess,datetime,hashlib
from pathlib import Path as P
folder,co,permit,*nums=sys.argv[1:]
src=P('../bab86af8/batch_a4685c9d/w9_F164_F180_a4685c9d');base=P('../bab86af8/eq_bab86af8/off.py');sha=lambda f:hashlib.sha256(f.read_bytes()).hexdigest()
assert sha(base)=='54a57f7fa049be726d11f935d3453ad775b21c2592c2916fbc6697a4c7f6e7b3'
for i,x in enumerate(csv.DictReader(open('day1_c6c61455.csv')),1):
 if str(i) not in nums:continue
 name='w9_b013_85ecdb32' if i==13 else x['root'];cs=x['cases'].split(',');c=x['cases'];cap=int(x['cap_B']);diag=False;wall={i:x['h_rt']};h,m,sec=map(int,wall[i].split(':'));limit=h*3600+m*60+sec-300
 d=P(folder)/name;d.mkdir(parents=True);root='/groups/kareem/[用户]/L26_33_20261208/'+name
 for line in (src/'inputs_v5.sha256').read_text().splitlines():
  h,n=line.split();f=src/n
  if n in ('EXPERIMENT_CARD.md','production_wave.py','driver.diff'):continue
  assert sha(f)==h,n
  if n not in ('submit_wave.sh','write_gate.py','preflight_46aa038f.py'):(d/n).write_bytes(f.read_bytes());continue
  s=f.read_text().replace(src.name,name).replace('L2633WF164_F180','L2633'+f'B{i:03}').replace('06:00:00',wall[i]).replace('21300',str(limit)).replace("{'F180', 'F164'}",repr(set(cs)))
  s=s.replace('250000000',str(cap)).replace('240000000',str(cap-10000000))
  if n=='submit_wave.sh':
   assert s.count('export BASE_BYTES=')==1
   s=s.replace('export BASE_BYTES=', 'export SENS_ROOT="$PILOT_ROOT"\nexport BASE_BYTES=')
  (d/n).write_text(s)
 mirror=d/'mirror.py'; text=mirror.read_text(); anchor='        return sys.__stdout__.write(s)'; assert text.count(anchor)==1
 mirror.write_text(text.replace(anchor,'        if any(\'"stage": "\'+k+\'"\' in s for k in (\'native_library_verified\',\'two_modal_smoke_pass\',\'calibration_trial\',\'calibrated\')):\n            self.pending=True\n            if \'"stage": "calibrated"\' in s:\n                import json,transfer_audit_85 as audit\n                case=json.loads(s)[\'case\']\n                if case in audit.special:\n                    try: evidence=audit.observe(sys._getframe(2).f_locals)\n                    except Exception as exc: evidence=dict(passed=False,error=str(exc))\n                    sys.__stdout__.write(json.dumps(dict(stage=\'transfer_audit\',case=case,**evidence),allow_nan=False)+\'\\n\')\n'+anchor))
 (d/'transfer_audit_85.py').write_bytes(P('transfer_audit_85.py').read_bytes())
 keys={a:{k:tuple(range(10)) for k in ('WIND','EQ')} for a in cs};total=20*len(cs)
 orig=base.read_text();t=re.sub('^KEYS = .*$', 'KEYS = '+repr(keys),orig,flags=re.M).replace('attempted!=40 or written!=40',f'attempted!={total} or written!={total}')
 drv=d/'production_wave.py';drv.write_text(t);(d/'driver.diff').write_text(''.join(difflib.unified_diff(orig.splitlines(True),t.splitlines(True),'off.py','production_wave.py')))
 assert subprocess.check_output(['patch','--batch','--fuzz=0','-R','-s','-o','-',drv],input=(d/'driver.diff').read_bytes())==base.read_bytes()
 gate='WIND 1 NormDispIncr 1e-10与1943318同荷载1e-9对照，8层原步层间角绝对峰|a-b|/max(a,b)，双零为0，逐层≤0.1%释放20条，另报100Hz误差；缺项不判。不增生产条数。' if diag else '十风十震唯一且有限、谱门、双模态、中位延性[2,4]、原阶梯、风1e-9震1e-7，原峰核对，100Hz逐层差超1%存500Hz；不因单根多转存扣框架，累计>5%或正式求解失败停报。'
 (d/'EXPERIMENT_CARD.md').write_text(f'L26.33 #dcf67eae {c}\n① {c} '+('收紧容差后原峰稳定' if diag else '可交付完整风震响应')+f'\n② 相对{sha(base)}仅KEYS、末行核对及总数'+('、诊断风容差' if diag else '')+f'，见driver.diff。外围#85ecdb32设SENS_ROOT、同步启动及校准日志、旁读梁端。\n③ {drv.resolve()} {sha(drv)} inputs_v5.sha256\n④ {root} run.stdout/run.stderr/run.exitcode long 1核4G {wall[i]} 内限{limit}s {co} {permit} 序{i}，ID见滚动台账。\n⑤ {datetime.datetime.now().astimezone().isoformat()} 冻结：单框架超过frames_c6c61455.csv中alert_h即报，验收后回填⑤和已提取；{gate} F216/221/226/231/236转换梁四端线弹性需求比对上下邻层普通端合并中位数逐端相对差≤1e-9，缺证或不过仅扣该框架并报。开跑5分钟内核早退。\n')
 (d/'inputs_v5.sha256').write_text(''.join(f'{sha(f)}  {f.name}\n' for f in sorted(d.iterdir())))
 subprocess.run(['bash','-n',d/'submit_wave.sh'],check=True)
 for f in d.glob('*.py'):compile(f.read_bytes(),str(f),'exec')
 assert sum(f.stat().st_size for f in d.iterdir())<10000000
 print(name,wall[i],limit,sha(drv)[:12])