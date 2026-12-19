from pathlib import Path as P
import os,hashlib,json,tarfile,time,textwrap
os.chdir(P(__file__).resolve().parent)
sha=lambda f:hashlib.sha256(P(f).read_bytes()).hexdigest()
def put(f,s):
 if f.endswith('.py'):compile(s,f,'exec')
 with open(f,'x') as h:h.write(s)
P('private').mkdir();P('private/.nopublish').touch();P('private/final').mkdir()
a=json.load(open('../arms.freeze.json'));assert all(sha('../'+f)==h for f,h in a['sha256'].items())
old=P('../modal.py').read_text();put('legacy.py',old)
s=old.replace("f=g.new_tensor(r['natural_hz']);a=g.new_tensor(r['zeta']);k=len(f)","pairs=sorted((f,a) for f,a in zip(r['natural_hz'],r['zeta'],strict=True) if f<=50 and a<1)[:16]\n  f=g.new_tensor([p[0] for p in pairs]);a=g.new_tensor([p[1] for p in pairs]);k=len(f)")
line=next(l for l in s.splitlines() if 's=torch.complex' in l)
s=s.replace(line,'''  rate=torch.cat((w,tau.reciprocal()))
  root=torch.sqrt(torch.complex(z*z-1,torch.zeros_like(z)))
  poles=torch.complex(-z*w+w*root.real,w*root.imag)
  s=torch.cat((poles,-tau.reciprocal().to(poles.dtype)))*.01''')
put('modal.py',s);put('arms.py',P('../arms.py').read_text());put('adapter.py',P('../adapter.py').read_text().replace('eigvals_only=True)[:16]','eigvals_only=True)'))
a.update(approval='L26.33-批-20261213-19',parent=sha('../arms.freeze.json'),physical='first 16 sorted f<=50 Hz and zeta<1, original logspace fill; principal complex sqrt(zeta²-1)');a['sha256'].update({f:sha(f) for f in ['arms.py','modal.py','adapter.py']});put('arms.freeze.json',json.dumps(a,indent=2,ensure_ascii=False))
p=P('../pilot17.py').read_text();base,body=p.split('seed=1;',1);body='torch.manual_seed'+body.split('torch.manual_seed',1)[1];body=body.replace("'pilot17.py'","'run19.py'").replace("'rows.json')]","'rows.json')]+[tag,seed,sha('training.freeze.json') if tag.startswith('formal') else None]").replace("'pilot.json'","tag+'.json'").replace("'TRAIN_START',","'TRAIN_START',tag,").replace("'PILOT_DONE',","'DONE',tag,")
body=body.replace('if Path(\'resume.pt\').exists():',"if Path('resume.pt').exists() and torch.load('resume.pt',map_location='cpu',weights_only=True)['id']==ident:")
body=body.replace('for j,k in enumerate(keys):',"for j,k in enumerate(keys):\n  if tag=='replay' and j==212:return\n  if tag=='replay' and j<12:assert list(k)==prior[j]").replace('loss.backward();torch.nn','loss.backward();gn=torch.nn').replace('opt.step();total+=loss.detach()',"""if_placeholder=0
  if tag=='replay':
   assert all(t.grad is not None for t in m.parameters())
   with open('C.jsonl','a') as log:print(json.dumps([j+1,k,loss.item(),gn.item()],allow_nan=False),file=log)
  opt.step();total+=loss.detach()""".replace('if_placeholder=0',''))
body=body.replace("with open(tag+'.json'", "torch.save(weights,tag+'.pt')\nwith open(tag+'.json'").replace('dict(id=ident,history','dict(model_sha=sha(tag+\'.pt\'),id=ident,history')
prior=[json.loads(l)['key'] for l in open('../diag18bbbd1f/steps.jsonl')];assert len(prior)==12 and prior[-1]==['F131',8]
put('run19.py',base+'prior='+repr(prior)+'\ndef run(tag,seed):\n'+textwrap.indent(body,' ')+'\n'+P('gate.inc').read_text())
assert sha('../private/src.tar')=='4f123d6c16c41877ec5cd441eda80dbded5110ff9dabbc8e1cb12eb0d67749ff'
with tarfile.open('../private/src.tar') as t,tarfile.open('private/src.tar','x') as u:
 for f in [*a['sha256'],'arms.freeze.json','legacy.py','candidate.json','rows.json','run19.py']:
  if f=='rows.json':u.addfile(t.getmember(f),t.extractfile(f))
  else:u.add(f if P(f).exists() else '../'+f,arcname=f)
vm=P('../launch17.py').read_text().replace("b=b''.join",f"assert hashlib.sha256(P('src.tar').read_bytes()).hexdigest()=='{sha('private/src.tar')}'\nb=b''.join").replace('pilot17.py','run19.py').replace('str(int(time.time())+5100)','str(DEADLINE)').replace('python3 -u run19.py','timeout --signal=TERM '+"'+str(int(DEADLINE-time.time()+100))+'"+'s python3 -u run19.py');put('vm.py',vm)
put('EXPERIMENT_CARD.md',f'''L26.33-批-20261213-19 #49fb1169
① 修复后 M0 原失败步及后200步有限。
② 复合改动：先滤全谱再取16，沿原规则补，复开方一般极点；四臂同改。来源本线EQ批17。
③ arms.freeze.json {sha('arms.freeze.json')}；run19.py {sha('run19.py')}；../candidate.json {sha('../candidate.json')}
④ l2633-f19-49fb1169 L4 private/final/pilot.log；累计15 CU含1.44。
⑤ {time.ctime()} EST B2四框EQ00未变初始化与输出最大绝对差≤1e-6，变者报差；M0全179框含变体前向有限；种子1重放212步损失梯度有限。全过从头试跑，81–100无新低才冻结并独立三种子。不读留出。
''');print(sha('arms.freeze.json'))