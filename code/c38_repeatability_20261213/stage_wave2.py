import sys,csv,json,hashlib,tempfile,subprocess,datetime,zipfile,shutil,os
from pathlib import Path as P
R=P(__file__).resolve().parent;os.chdir(R);B=P('bg3H_rep1'); T=P.home()/'luw_tmp/c38_d846acd1';F=P('../voxfix_rerun_20261130_0837/batch23_f73ef7e0'); E='python_env_9ede6bbb.sh'
x={a['tag']:a for a in csv.DictReader(open('INPUT_FREEZE.csv'))}; tag=sys.argv[1];a=x[tag];orig=x[B.name]; k=tag.rsplit('_',1)[0]; n,wall,formula,cells,steps,count,rows={'caseD':('D',3810,'2340*1.5+300',850*550*400,33767,553,33),'caseA_dx2':('A_dx2',1157,'ceil(571*1.5+300)',544*352*292,32000,550,186),'bg1H':('BG_1H',324,'16*1.5+300',170*110*160,14487,554,195),'bg3H':('BG_3H',1259,'ceil(759*1.5+120)',510*330*280,43461,554,200)}[k]
assert n!='D' or tag=='caseD_rep1'; root='/users/[用户]/luw_c38_d846acd1/'+tag
D=T/'wave2'/tag;D.parent.mkdir(exist_ok=True);D.mkdir();pay=P(a['payload']);sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
for src,dest,digest in [(pay,pay.name,a['payload_sha256']),(P(a['deck']),'seed.luwpf',a['deck_sha256']),(F/'condor/retry_9ede6bbb'/E,E,'2f34b1c8f72452a9e454e77fe887229e91cccd27526494131d9240921afe2d18')]:
 shutil.copyfile(src,D/dest);assert sha(D/dest)==digest
for f in ['node.py','run.sh','job.sub']:
 s=(B/f).read_text().replace(B.name,tag).replace('BG_3H',n).replace('BG 3H',n).replace('payload_3H.tar.gz',pay.name).replace('1136)',str(wall)+')').replace('1090s',str(wall-40)+'s').replace('510*330*280*19*4',str(cells*19*2)).replace('free < 8192','free < 18000').replace('time.time()+3300','time.time()+'+str(wall)).replace('min(end-120,time.time()+2400)','end-55').replace('dict(info,core=stub_core) if stub_core else info',"dict(info,core=json.loads((d/'fixture_core.json').read_text())) if stub else info")
 s=s.replace('limit=100_000_000','limit=300_000_000').replace('target = out/dest.name',"if dest.stat().st_size>9_900_000: raise RuntimeError('ZIP over transfer limit')\n            target = out/dest.name")
 for q in ['payload_sha256','original_sha256','deck_sha256']:s=s.replace(orig[q],a[q])
 (D/f).write_text(s)
(D/'run.sh').chmod(0o755);subprocess.run(['bash','-n',D/'run.sh'],check=True)
(D/'EXPERIMENT_CARD.md').write_text(f"""1. {n} velocity changes with inlet realization.
2. Only seed {a['seed']}; CO-9ed06a5d #3d8246d8 #1d00c2bf. A40 Lead limit {formula}={wall}s.
3. {root}/seed.luwpf {a['deck_sha256']}
4. Pending {root}/job.<id>.log
5. Frozen {datetime.datetime.now().astimezone()}: one start, exit zero, GPU identity, published native flags, geometry pass, registration +2,+2, {steps} steps, {count} samples, ZIP hashes, {rows} selected rows matching IDs/coordinates/flags, velocity nonidentity.
""")
(D/'SHA256SUMS').write_text(''.join(sha(f)+'  '+f.name+'\n' for f in sorted(D.iterdir())))
sys.path.insert(0,str(D));import node
with tempfile.TemporaryDirectory(dir=T) as tmp:
 w=P(tmp);out=w/'return';out.mkdir();stub=(F/('v2' if n=='BG_1H' else 'v4')/'stub.py').resolve();print(tag,sorted(i.name for i in D.iterdir()),stub)
 assert node.run(w,D/pay.name,out,[sys.executable,str(stub)])==0
 with zipfile.ZipFile(out/(n+'_result.zip')) as z:
  assert not z.testzip();reg=json.loads(z.read('production_registration.json'));assert reg['selected_offset_xy_m']==[2,2];print('FIXTURE_ONLY',z.read('case_status.json'),reg['status'])
L=R/tag;L.mkdir()
for i in D.iterdir():
 if i.name not in (pay.name,E):shutil.copyfile(i,L/i.name)
