import sys,os,csv,json,types,hashlib,difflib,subprocess
from pathlib import Path as P
src=P('base_3e6dfcc0/w9_b036_dcf67eae');d=P(sys.argv[1])/src.name;d.mkdir(parents=True)
sha=lambda f:hashlib.sha256(f.read_bytes()).hexdigest()
for f in src.iterdir():
 if f.name not in ['mirror.py','EXPERIMENT_CARD.md','inputs_v5.sha256']:(d/f.name).write_bytes(f.read_bytes())
old=(src/'mirror.py').read_text();new=old.split('if __name__')[0]+P('outer_3e6dfcc0.py').read_text()
(d/'mirror.py').write_text(new)
def diff(a,b,n):return ''.join(difflib.unified_diff(a.splitlines(True),b.splitlines(True),'original/'+n,'updated/'+n))
(d/'mirror.diff').write_text(diff(old,new,'mirror.py'))
x=next(x for x in csv.DictReader(open('day1.csv')) if x['root']==src.name); w=next(x for x in csv.DictReader(open('wall_fixed8.csv')) if x['root']==src.name)
s=(d/'submit_wave.sh').read_text(); t='timeout '+str(int(w['seconds'])-300)+' ';assert t in s and w['h_rt'] in s
h,m,v=map(int,x['h_rt'].split(':'));o=s.replace(w['h_rt'],x['h_rt']).replace(t,'timeout '+str(h*3600+m*60+v-300)+' ')
(d/'wall.diff').write_text(diff(o,s,'submit_wave.sh'))
os.environ['PILOT_ROOT']=str(d.resolve());sys.path.insert(0,str(d.resolve()));import mirror as M
M.inventory=lambda:1;M.sync=lambda:None
assert sha(d/'production_wave.py')==sha(src/'production_wave.py')
results=[]
for mode in ('first','middle','all_pass','partial','other','holdout','missing','last'):
 r=d.parent/('fixture_'+mode);r.mkdir();M.root=r
 cs=['F122','F145','F092'];bad={'middle':cs[1],'all_pass':None,'missing':None,'last':cs[2]}.get(mode,cs[0])
 (r/'geometry_manifest.csv').write_text('geometry_id,split,seed\n'+''.join(c+','+('holdout' if mode=='holdout' else 'train')+',11\n' for c in cs))
 log=[];p=types.SimpleNamespace(KEYS={c:{k:range(10) for k in ('WIND','EQ')} for c in cs},emit=lambda **kw:log.append(kw))
 def pilot():
  for c in p.KEYS:
   p.emit(stage='spectrum_gate',case=c,passed=c!=bad,seeds=list(range(9)),bands=[1],by_band_floor=[[0.9]])
   if c==bad:
    if mode=='partial':(r/(c+'.json')).touch()
    raise ValueError('other' if mode=='other' else M.GATE)
   for k in p.KEYS[c]:
    p.emit(stage='loader',case=c,kind=k)
    for j in range(10):
     for st in ('load','solve_complete','written'):p.emit(stage=st,case=c,kind=k,index=j)
     if mode!='missing':(r/f'{c}_{k}_{j:02}.npy').touch(exist_ok=False)
   p.emit(stage='geometry_end',case=c,written=20)
  raise_if=len(p.KEYS)!=3
  if raise_if:raise RuntimeError('fixed count')
  p.emit(stage='end',written=60)
 p.pilot=pilot
 try:rc=M.run(p)
 except (ValueError,RuntimeError) as e:
  assert str(e)=={'partial':M.GATE,'other':'other','holdout':M.GATE,'missing':'missing file'}[mode];rc='STOP'
 assert rc==({'first':23,'middle':23,'last':23,'all_pass':0}.get(mode,'STOP'))
 if rc!='STOP':
  assert log[-1]['completed']==[c for c in cs if c!=bad] and log[-2]['written']==(40 if bad else 60)
  assert len([x for x in log if x['stage']=='psd_skip'])==int(bool(bad))
 results.append(dict(mode=mode,rc=rc,files=len(list(r.glob('*.npy'))),summary=log[-1],skip=[x for x in log if x['stage']=='psd_skip']))
 print(mode,rc,results[-1]['files'])
(d/'dryrun.json').write_text(json.dumps(dict(test='synthetic events; no solver',mirror=sha(d/'mirror.py'),driver=sha(d/'production_wave.py'),cases=results),indent=2))
card=(src/'EXPERIMENT_CARD.md').read_text().replace(str(src.resolve()),str(d.resolve())).replace('外围仅加SENS_ROOT','外围加SENS_ROOT及#3e6dfcc0训练谱门续跑，见mirror.diff、dryrun.json；退出23仅表示跳过且余项齐全，计数减20/框；留出、已有结果、其他错误停。mirror.py '+sha(d/'mirror.py')+' #2610f13b ')
(d/'EXPERIMENT_CARD.md').write_text(card)
(d/'inputs_v5.sha256').write_text(''.join(f'{sha(f)}  {f.name}\n' for f in sorted(d.iterdir())))
subprocess.run(['sha256sum','--quiet','-c','inputs_v5.sha256'],cwd=d,check=True);subprocess.run(['bash','-n','submit_wave.sh'],cwd=d,check=True);print(sha(d/'production_wave.py'),len(list(d.iterdir())),sum(f.stat().st_size for f in d.iterdir()))
