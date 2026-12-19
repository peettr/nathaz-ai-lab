import csv,hashlib,subprocess,sys,os,re,difflib,ast
from pathlib import Path as P
H=lambda b:hashlib.sha256(b).hexdigest()
out=P(sys.argv[1]);out.mkdir(); rows=list(csv.DictReader(open('caps_3cc77f9d_v2.csv')))[3:];assert len(rows)==43
train={r['case']:int(r['floors']) for r in csv.DictReader(open('frames.csv')) if r['split']=='train'}
a=[r['cases'] for r in rows];assert len(set(a+['F021']))==44
plan=[['F021',a[0]]]+[a[i:i+6] for i in range(1,43,6)];summary=[];inventory=[]
for i,g in enumerate(plan):
 eq=i<8;kind='EQ' if eq else 'WIND';r=rows[0 if eq else i-8];src=P('released3cc')/r['root'];root=f'eq{i+1:02}_c44519f3' if eq else f'wind{i+50:03}_c44519f3';d=out/root;d.mkdir();f={}
 for line in (src/'inputs_v5.sha256').read_text().splitlines():
  h,n=line.split()
  if n=='EXPERIMENT_CARD.md':continue # Lead annotated; never copied
  b=(src/n).read_bytes();assert H(b)==h,n;f[n]=b
 keys={x:{'WIND':() if eq else tuple(range(10)),'EQ':tuple(range(3 if x=='F021' else 0,10)) if eq else ()} for x in g};N=sum(len(v[kind]) for v in keys.values());w={x:2*train[x]+1 for x in g};base=4*4001*sum(w[x]*len(keys[x][kind]) for x in g);cap=((base+4*16000*4*max(w.values())+2000000+1000000*len(g)+999999)//1000000)*1000000 if eq else int(r['cap_B']);output=cap-(2000000 if eq else 10000000)
 if eq:assert cap==[12,32,33,37,41,45,52,58][i]*10**6
 cap=[24,71,72,76,80,84,91,97][i]*1000000;output=cap-2000000
 for x in g:
  for j in keys[x][kind]:inventory.append((root,x,kind,j,train[x]))
 diff=''
 for name in ['production_wave.py','write_gate.py','preflight_46aa038f.py','submit_wave.sh']:
  s=old=f[name].decode()
  if name=='production_wave.py':
   s=re.sub('^KEYS = .*$', 'KEYS = '+repr(keys),s,flags=re.M).replace('attempted!=20 or written!=20',f'attempted!={N} or written!={N}').replace("loader_seen!={'WIND', 'EQ'}",'loader_seen!='+repr({kind}));assert f'attempted!={N} or written!={N}' in s and 'loader_seen!='+repr({kind}) in s
  if name=='write_gate.py':s=s.replace('>'+r['cap_B']+':',f'>{cap}:').replace('>'+r['output_B']+':',f'>{output}:');assert f'>{cap}:' in s and f'>{output}:' in s
  if name.startswith('preflight'):
   s=s.replace('>='+repr({r['cases']}),'>='+repr(set(g)));s,c=re.subn(r'\d+(?=-4096-1[01],251)',"int(os.environ['PILOT_WRITE_CAP'])",s);assert c==2 and '>='+repr(set(g)) in s
  if name.endswith('.sh'):
   s=s.replace(r['root'],root).replace('PILOT_WRITE_CAP='+r['cap_B'],f'PILOT_WRITE_CAP={cap}');s=re.sub('^#\\$ -N .*','#$ -N L33'+root.split('_')[0],s,flags=re.M);assert f'PILOT_WRITE_CAP={cap}' in s and root in s
   if eq:s=re.sub(r'h_rt=[0-9:]+','h_rt='+('00:30:00' if not i else '01:00:00'),s.replace('-le 10000000','-le 2000000'));s=re.sub(r'/usr/bin/timeout \d+',f'/usr/bin/timeout {1500 if not i else 3300}',s)
   else:s=s.replace('set -eu','exit 99 # HOLD until new permission\nset -eu',1)
  else:compile(s,name,'exec')
  diff+=''.join(difflib.unified_diff(old.splitlines(True),s.splitlines(True),'old/'+name,'new/'+name));f[name]=s.encode()
 f['split.diff']=diff.encode();f['EXPERIMENT_CARD.md']=f'''#c44519f3 批05/06 CO-1155d102 #5f62800f-{i+1}，eq01退出0且验收后才放余根。来源 {src}、frames.csv。
① 分段保持原生产求解和校准。② 仅键、末计数及对应加载种类、帽及包级自检和调度配置。{kind} {keys}
③ {d.absolute()}/production_wave.py SHA256 {H(f['production_wave.py'])}，总/输出 {cap}/{output} B。
④ 未交 /groups/kareem/[用户]/L26_33_20261208/{root}/run.stdout
⑤ 12-13 19:26 美东，原荷载摘要、双模态、原峰及谱门、校准延性[2,4]，求解失败即停报。保存每框factor，F021与旧根、风与震相对差≤1e-6。风待通知。'''.encode()
 for n,b in f.items():(d/n).write_bytes(b)
 subprocess.run(['bash','-n','submit_wave.sh'],cwd=d,check=True);s=f['preflight_46aa038f.py'].decode();code='import os\n'+s[s.index('from write_gate import'):s.index('binary_check();')];log=subprocess.check_output([sys.executable,'-B','-c',code],cwd=d,env=dict(os.environ,PILOT_WRITE_CAP=str(cap)));assert b'verified' in log
 f['offline.txt']=log;(d/'offline.txt').write_bytes(log);m=d/'inputs_v5.sha256';m.write_text(''.join(H(b)+'  '+n+'\n' for n,b in f.items()));subprocess.run(['sha256sum','--quiet','-c',m.name],cwd=d,check=True);assert sum(p.stat().st_size for p in d.iterdir())<2000000
 summary.append((root,kind,N,base if eq else '',cap,output,H(m.read_bytes())))
assert len(set(x[1:4] for x in inventory))==len(inventory)==437
for name,data in [('plan.csv',[('root','kind','count','eq_base_B','cap_B','output_B','manifest_sha256')]+summary),('keys.csv',[('root','case','kind','index','floors')]+inventory)]:
 with (out/name).open('x') as stream:csv.writer(stream).writerows(data)
print(out.absolute(),len(summary),sum(x[2] for x in summary[:8]),sum(x[2] for x in summary[8:]),sum(x[4] for x in summary[:8]))
