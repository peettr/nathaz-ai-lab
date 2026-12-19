# 用法：ssh … 'echo X rc; grep spectrum_gate run.stdout; tail -1 run.stdout' | python3 lead_check.py 审计jsonl ；由原日志复核谱门、条数，由审计列延性、转存、回退
import json,sys
n=ok=0
for l in sys.stdin:
  if l[0]=='X':print(l.strip())
  if l[0]!='{':continue
  d=json.loads(l)
  if d['stage']=='spectrum_gate':
    t=[(b['lower']<=x<=b['upper']) for b,v in zip(d['bands'],d['by_band_floor']) for x in v];n+=len(t);ok+=sum(t);print(d['case'],len(t),sum(t))
  elif d['stage']=='end':print({k:d.get(k) for k in('written','failed','full_resolution_count')})
print('谱门',ok,'/',n)
for l in open(sys.argv[1]):
  r=json.loads(l);v=r['valid'];f=[x['fallback'] for x in v if x['fallback']]
  print(r['root'],len(v),'500Hz',[(x['case'],x['kind'],x['index']) for x in v if x['hz']==500],'回退',len(f),'条',sum(f),'步',{k:round(g['mu_median'],3) for k,g in r['gates'].items()})
