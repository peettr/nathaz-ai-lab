import json,csv,re,sys
from pathlib import Path as P
out=P(sys.argv[1]); reg=P('registry2138.txt').read_text().splitlines(); assert len(reg)==32
jobs={}; receipts=[]
for i in range(1,9):
 root=f'eq0{i}_c44519f3'; a,b,c,d=reg[4*i-4:4*i];j=a.split('「')[0].split()[1];f=('wall23034c60/' if i>4 else '')+f'reg0{i}.txt';s=P(f).read_text();assert '已登记：CRC 作业 '+j in s and root in b and '#c44519f3' in c and ('CO-1155d102' if i<=4 else 'CO-23034c60') in d
 jobs[root]=(j,f'#5f62800f-{i}',d.split('：')[1]); receipts.append(root+' '+str(jobs[root])+' '+f+'\n'+s)
plan=list(csv.DictReader(open('keys.csv'))); roster={r['case']:r['root'] for r in plan};target=list(csv.DictReader(open('../cache_target_c44519f3.csv')));t={(r['case'],int(r['index'])) for r in target if r['kind']=='EQ'};assert len(t)==len(target)==1590 and len(roster)==44 and len(plan)==437 and all((c,i) in t for c in roster for i in range(10))
rows={}; gates={}
for f in ['../audit050_partial.json','audit01.json','audit02.json','audit_partial34.jsonl']+sys.argv[2:]:
 for line in open(f):
  x=json.loads(line);root=x['root'];gates.update(x['gates'])
  for v in x['valid']:
   if v['kind']!='EQ':continue
   c,i=v['case'],v['index'];assert c in roster and (c,i) not in rows and i in range(10) and (root==roster[c] or (c=='F021' and i<3)) and all(re.fullmatch('[a-f0-9]{64}',v[k]) for k in ['load','sha']); rows[c,i]=(root,x['log'],v['load'],v['sha'],max(v['replay']))
frames=[]
for c,r in roster.items():
 g=gates.get(c,{});idx=[i for i in range(10) if (c,i) in rows];missing=' '.join(f'EQ{i:02}' for i in range(10) if i not in idx);frames.append([c,r,*jobs[r],len(idx),missing,g.get('factor'),g.get('mu_median'),max((rows[c,i][-1] for i in idx),default=None),'待终态' if not idx else '部分初核' if missing else '初核齐'])
out.mkdir();(out/'receipts.txt').write_text('\n'.join(receipts));
for name,h,body in [('frames','case root job permit CO checked pending factor mu_median max_replay status',frames),('provenance','case index source log_sha load_sha response_sha max_replay',[[*k,*v] for k,v in sorted(rows.items())])]:
 with (out/(name+'.csv')).open('x',newline='') as f:w=csv.writer(f);w.writerow(h.split());w.writerows(body)
print(out.resolve(),len(receipts),len(frames),sum(not f[6] for f in frames),len(rows),len(t),[f[:7] for f in frames if 0<f[5]<10])
