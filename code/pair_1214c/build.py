from pathlib import Path as P
import hashlib,shutil,subprocess as sp,datetime
base=P('../diag_1214b');sp.run(['sha256sum','-c','inputs.sha256'],cwd=base,check=True)
def sha(f):return hashlib.sha256(f.read_bytes()).hexdigest()
line=P('../G0_20261214_a/release/EXPERIMENT_CARD.md').read_text().splitlines()[10]
for key,n,h in [('P8',2,20),('G0b',1,10)]:
 out=P(key);out.mkdir();name='L26_29_'+key+'_1214c';root='/groups/kareem/[用户]/'+name
 for a in ('0','constant','system'):shutil.copytree(base/a,out/a)
 shutil.copyfile('worker.py',out/'worker.py');shutil.copyfile(base/'collect.py',out/'collect.py')
 def edit(k,x,y,num=1):
  p=out/'system'/k;s=p.read_text();assert s.count(x)==num;p.write_text(s.replace(x,y))
 edit('controlDict','writeInterval 160;', 'writeInterval 40;');edit('decomposeParDict','Subdomains 4','Subdomains '+str(n))
 if n==2:edit('fvSolution','nCorrectors 2','nCorrectors 8')
 else:
  a,b=1.,1.1
  for _ in range(70):
   q=(a+b)/2
   if .005*sum(q**j for j in range(590))<59.5:a=q
   else:b=q
  edit('blockMeshDict','652.00807452028',str(q**589),4)
 s=(base/'run.sh').read_text().replace('L26_29_diag_1214b',name).replace('#$ -pe smp 5\n','#$ -pe smp 2\n' if n==2 else '').replace('02:00:00',str(h)+':00:00').replace('$NSLOTS == 5','${NSLOTS:-1} == '+str(n)).replace('driver.py','worker.py').replace('6600-SECONDS',str(3600*h-900)+'-SECONDS').replace('export HOME=', 'export NSLOTS=${NSLOTS:-1} HOME=')
 (out/'run.sh').write_text(s);sp.run(['bash','-n',out/'run.sh'],check=True)
 manifest=out/'inputs.sha256';manifest.write_text(''.join(sha(f)+'  '+str(f.relative_to(out))+'\n' for f in sorted(out.rglob('*')) if f.is_file()))
 card=out/'EXPERIMENT_CARD.md';card.write_text(f'''L26.29-批-20261214-04 {key} {datetime.datetime.now().isoformat()} EST
① {"P8 能稳定达到无扰周期态并符合原卡三项容差。" if n==2 else "仅对照，不判 G0；两者进入周期态后，以P8为分母，St、Cl幅值、平均Cd相对差绝对值均≤1%才可供Lead考虑。"}
② 相对原卡复合改动：{ "首层0.001D，修正8次" if n==2 else "首层0.005D，修正2次" }，{n}核，增加检查点及自动停。60D，240×590，OF10 backward，初步0.0002、上限0.004、maxCo 0.65。出口压力0及初场横向扰动0.001为假设。短测0→0.002→重启0.004并模拟失败回传，正式独立从0起。40/80/120/160留U、phi及各自_0、p和uniform/time，网格随40留。第50步后p1连续20步>0.5或Co非有限自动停，失败保留力和日志。
③ {manifest.resolve()} SHA256 {sha(manifest)}
④ 待许可及登记；{root}/uge.log，run.exitcode，{n}核×{h}h。0 SU。
⑤ 继承原卡（下引判据仅由正式组执行）；未稳不判，续算另核上限，Step 1不提交。
{line}
''');print(card.resolve(),sha(manifest));sp.run(['sha256sum','-c','inputs.sha256'],cwd=out,check=True)
