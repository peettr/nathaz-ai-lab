import hashlib,csv,subprocess,difflib,re,sys,datetime
from pathlib import Path as P
sha=lambda b:hashlib.sha256(b).hexdigest()
rows=list(csv.DictReader(open('caps_3cc77f9d_v2.csv')));assert sum(int(x['cap_B']) for x in rows[3:])==8810000000
for i in map(int,sys.argv[1:]):
 eq=i==50;k='050eq' if eq else f'{i:03}';root='w9_b050eq_3cc77f9d' if eq else rows[i-55]['root'];src=P('live' if i<68 else 'candidate_9f053d8d')/f'w9_b{i:03}_dcf67eae';dest=P('released3cc')/root;draft=P('draft_3cc77f9d');cap=100000000 if eq else int(rows[i-55]['cap_B']);old=90000000 if eq else int(rows[i-55]['old_B']);files={};diff=''
 for line in (src/'inputs_v5.sha256').read_text().splitlines():
  h,n=line.split();b=(src/n).read_bytes();assert sha(b)==h or eq and n=='EXPERIMENT_CARD.md',n
  if n in ['production_wave.py','submit_wave.sh','mirror.py','write_gate.py']:
   s=b.decode();t=(draft/n).read_text() if eq else s
   if not eq and n in ['submit_wave.sh','write_gate.py']:t=s.replace(str(old),str(cap)).replace('>'+str(old-10000000)+':','>'+str(cap-10000000)+':')
   diff+=''.join(difflib.unified_diff(s.splitlines(True),t.splitlines(True),'old/'+n,'new/'+n));b=t.encode()
  files[n]=b
 sh=files['submit_wave.sh'].decode();g=files['write_gate.py'].decode();assert root in sh and 'PILOT_WRITE_CAP='+str(cap) in sh and f'>{cap}:' in g and f'>{cap-10000000}:' in g and 'export SENS_ROOT=' in sh,i
 card=files['EXPERIMENT_CARD.md'].decode().split('⑤ 终态')[0];card=re.sub(r'#(?:28ee762e|f7ddcad4)-[0-9]+','#a5159f5f-'+k,card).replace(str(src.absolute()),str(dest.absolute()))
 if eq:card=f"""L26.33 #3cc77f9d F021
① 同校准补齐 EQ03–09
② 相对旧根仅改KEYS、末行计数及loader集合；外围核校准、根及帽见 amendment.diff。driver.diff为旧根基线差分。
③ {dest.absolute()}/production_wave.py {sha(files['production_wave.py'])} inputs_v5.sha256
④ /groups/kareem/[用户]/L26_33_20261208/{root} run.stdout/run.stderr/run.exitcode long 1核4G 01:56:47 内限6707s CO-1158a209 #a5159f5f-050eq ID见滚动台账
⑤ {datetime.datetime.now().astimezone().isoformat()} 冻结：factor完全等于0.006877759366542874否则停报；7条唯一完整有限，双模态、谱门、延性中位[2,4]、原阶梯震1e-7、原峰核对，100Hz逐层差超1%存500Hz，累计>5%或正式失败停报。"""
 if i>=68:card=card.replace('申请f7ddcad4-'+k,'#a5159f5f-'+k).replace('申请d142f4b5','CO-d142f4b5').replace('候选，未获许可，须预检通过后重新冻结','换帽候选，交前复核资源及冻结条件')
 assert '#a5159f5f-'+k in card;files['EXPERIMENT_CARD.md']=(card+f'\nL26.33-批-20261213-04 总帽{cap} B 增量{cap-10000000} B 252项 amendment.diff\n').encode();files['amendment.diff']=diff.encode();dest.mkdir(parents=True)
 for n,b in files.items():(dest/n).write_bytes(b)
 (dest/'inputs_v5.sha256').write_text(''.join(sha(b)+'  '+n+'\n' for n,b in files.items()));subprocess.run(['bash','-n','submit_wave.sh'],cwd=dest,check=True);subprocess.run(['sha256sum','--quiet','-c','inputs_v5.sha256'],cwd=dest,check=True);print(i,cap,sh.splitlines()[4],card.splitlines()[4][:165])
