import tarfile,hashlib,io,json,time,os
from pathlib import Path as P
os.chdir(P(__file__).resolve().parent)
o=P('../check20_afa14e03');sha=lambda p:hashlib.sha256(P(p).read_bytes()).hexdigest()
src=o/'private/src.tar';assert sha(src)=='954682ffccebd32fac3e88f056e165ef85d1434bd34fe16d51065cbccf9b50fb'
lines=(o/'run20.py').read_text().splitlines(True)
worker=''.join(lines[:30])+'''import copy,statistics
from decimal import Decimal as D
def gate(h):
 assert len(h)==200 and [r[0] for r in h]==list(range(1,201)) and np.isfinite(h).all()
 a=[D(str(r[3])) for r in h[-20:]];b=statistics.median([D(str(r[2])) for r in h[-10:]])
 med=statistics.median(a);span=max(a)-min(a);base=D('0.046793');assert med>0
 return dict(low=float(min(a)),high=float(max(a)),median=float(med),spread=float(span/med),raw10=float(b),improvement=float(1-b/base),stable=span<=med*D('.05'),epochs=100 if b>base*D('.95') else 200)
def save(f,d):
 text=json.dumps(d,sort_keys=True,allow_nan=False)
 if Path(f).exists():assert Path(f).read_text()==text
 else:Path(f).open('x').write(text)
def run(tag,seed,N):
'''+lines[32]+lines[33].replace('best=float(\'inf\');','').replace('run20','run21')+''' ema=copy.deepcopy(m).requires_grad_(False);ident.append(N)
 if Path(tag+'.json').exists():
  old=json.load(open(tag+'.json'));assert old['id']==ident and len(old['history'])==N and old['sha']==sha(tag+'.pt');return old['history']
 if Path('resume.pt').exists():
  ck=torch.load('resume.pt',map_location='cpu',weights_only=True);assert ck['id']==ident
  m.load_state_dict(ck['model']);ema.load_state_dict(ck['ema']);opt.load_state_dict(ck['opt']);history=ck['history'];assert len(history)<=N and [r[0] for r in history]==list(range(1,len(history)+1));torch.set_rng_state(ck['cpu']);torch.cuda.set_rng_state(ck['gpu']);os.rename('resume.pt','consumed.pt')
 avg=list(ema.parameters());raw=[p.detach() for p in m.parameters()]
'''+''.join(lines[36:41]).replace(',100):',',N):')+lines[43].replace('/158999','/(1590*N-1)')+lines[47]+'''   with torch.no_grad():torch._foreach_lerp_(avg,raw,0.0002)
  metric,scores=check(m);smoothed,es=check(ema);lossval=total.item()/1590;assert math.isfinite(lossval);history.append([ep+1,lossval,metric,smoothed])
  torch.save(dict(id=ident,model=m.state_dict(),ema=ema.state_dict(),opt=opt.state_dict(),history=history,cpu=torch.get_rng_state(),gpu=torch.cuda.get_rng_state()),'tmp.pt');os.replace('tmp.pt','latest.pt');print(time.time(),tag,*history[-1])
 torch.save(dict(id=ident,raw=m.state_dict(),ema=ema.state_dict()),tag+'.pt')
 save(tag+'.json',dict(id=ident,history=history,sha=sha(tag+'.pt'),raw_scores=check(m)[1],ema_scores=check(ema)[1]));return history
h=run('pilot',1,200);g=gate(h);save('gate.json',g);print('GATE',g)
if not g['stable']:print('STOP_EMA');sys.exit(0)
N=g['epochs'];save('training.freeze.json',dict(cfg,epochs=N,status='frozen',arms_sha=sha('arms.freeze.json'),worker_sha=sha('run21.py'),pilot_sha=sha('pilot.json'),gate_sha=sha('gate.json'),rows_sha=sha('rows.json')))
print('FROZEN',sha('training.freeze.json'))
v=[run('formal'+str(i),i,N)[-1][3] for i in [1,2,3]];save('result.json',dict(ema=v,rsd=statistics.stdev(v)/statistics.mean(v)));print('ALL_DONE',v)
'''
def put(f,s):
 compile(s,f,'exec');P(f).open('x').write(s)
put('run21.py',worker)
with tarfile.open(src) as t,tarfile.open('private/src.tar','x') as z:
 cfg=json.load(t.extractfile('candidate.json'));cfg.update(approval='L26.33-批-20261213-21',epochs=200,selection='last EMA for all four arms',ema='init copy; after each update decay 0.9998',cap_CU=30,gate='EMA last20 span/median <=.05 else stop; raw last10 median <=.95*0.046793 selects 200 else 100',columns=['epoch','loss','raw','ema'])
 P('candidate.json').open('x').write(json.dumps(cfg,sort_keys=True))
 for m in t:
  if m.name not in ('candidate.json','legacy.py','run19.py','run20.py'):z.addfile(m,t.extractfile(m))
 for f in ('run21.py','candidate.json'):z.add(f)
vm=(o/'vm.py').read_text().replace(sha(src),sha('private/src.tar')).replace('run20','run21').replace('echo $rc > pilot.done','sha256sum *.pt pilot.log *.json | grep -E "  (pilot|formal[123]|training.freeze|gate|latest|result)\\." > evidence.sha; echo $rc > pilot.done')
put('vm.py',vm)
c=(o/'control.py').read_text().replace('afa14e03','4f15a4a0').replace('a20','a21').replace('15100','29800').replace('15800','30500').replace('4.8','8.7').replace('3.6','7.8').replace('2.22+0.461','5.415+0.461').replace("'--keep','100'","'--keep','160','--max-total-mb','550','--ctx',os.environ['RC_DELEGATE_CTX']").replace("'A.json','B.json','C.jsonl','formal*','training.freeze.json','latest.pt'","'evidence.sha','*.pt','*.json'")
put('control.py',c)
P('EXPERIMENT_CARD.md').open('x').write(f'''① M0 EMA 末段是否稳定。数据来源：L26.33 训练1590与验证200条地震，不读两留出组。
② 批21：从头200轮全程余弦，逐步EMA，双验证；过门冻结再从头三种子。
③ candidate.json {sha('candidate.json')}，run21.py {sha('run21.py')}，private/src.tar {sha('private/src.tar')}。
④ l2633-a21-4f15a4a0，private/final/pilot.log；按上次29.6秒加余量取35秒×800轮+1500秒，2.73CU/h，含5.876约{5.876+29500*2.73/3600:.3f}CU；30500秒硬停。
⑤ {time.ctime()} EST；{cfg['gate']}；四臂只取末轮EMA，三种子样本标准差/均值。''')
print(sha('private/src.tar'))
