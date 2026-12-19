from pathlib import Path as P
import shutil,hashlib
src=P('../P8_R80_1215a');d=P('base');d.mkdir()
for name in ['system','constant','0']:shutil.copytree(src/name,d/name)
shutil.copyfile(src/'collect.py',d/'collect.py');shutil.copyfile('judge.py',d/'judge.py')
f=d/'system/controlDict';f.write_text(f.read_text().replace('startTime 80;', 'startTime 160;').replace('endTime 160;', 'endTime 166.088280061;').replace('writeInterval 40;', 'writeInterval 0.09512937595129375;'))
s=(src/'run.sh').read_text().replace('P8_R80_1215a','S1_base_1215a').replace('09:00','02:00').replace('6000000000','12000000000').replace('31500','5850').replace('worker.py source.sha256','worker.py judge.py roi.py source.sha256').replace('OMP_NUM_THREADS=1','OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1')
(d/'run.sh').write_text(s)
with (d/'source.sha256').open('x') as out:
 for line,folder,t in [('pair_1214c/audit_1954657','P8_1214c',40),('audit_1961822','P8_R80_1215a',160)]:
  name='restart_%s.tar.gz'%t
  h,=[x.split()[0] for x in (P('..')/line/'final.sha256').read_text().splitlines() if x.endswith('/'+name)]
  print(h+'  /groups/kareem/[用户]/L26_29_'+folder+'/'+name,file=out)
a=(src/'worker.py').read_text();s=a[:a.index('def gate')].replace('296000000','1998000000').replace('<275','<380').replace("if name!='restart_160.tar.gz' and (size>140000000 or len(list(root.rglob('*')))>150):\n   print('reserve final, skip',name);return False", "assert size<=1900000000").replace('forces/80','forces/160')
s+=a[a.index('def snapshot'):a.index('def stable')].replace("!=t or", "!=float(t) and abs(float(m['value'])-float(t))>1e-8 or")
s+=a[a.index('def restore'):a.index('def run')].replace('(40,80)','(40,160)').replace('source/(', 'home/(').replace("('80',)","('160',)").replace('snapshot(80)','snapshot(160)')
s+='''def package():
 times=sorted((float(x.name),x.name) for x in ranks[0].iterdir() if x.name[0].isdigit() and float(x.name)>=160)
 print('times',times);assert len(times)>=64
 with open('packages.sha256','x') as out:
  for i,(t,name) in enumerate(times[:64]):
   assert abs(t-(160+i/64/.16425))<1e-7,(t,i)
   files=snapshot(name);arc=P('phase_%02d.tar.gz'%i)
   with tarfile.open(str(arc),'w:gz',compresslevel=1) as z:
    for f,_,_ in files:z.add(str(f))
   with tarfile.open(str(arc)) as z:assert [(m.name,m.size) for m in z]==[(str(f),n) for f,n,_ in files]
   send(arc,arc.name);print(sha(arc)['.']+'  '+arc.name,file=out,flush=True)
   print('phase',i,name,arc.stat().st_size,flush=True)
   assert int(sp.check_output(['du','-sb','.']).split()[0])<11000000000
 return [x[1] for x in times[:64]]
def run():
 g=Guard();rc=99;end=166.088280061
 try:
  for line in P('source.sha256').read_text().splitlines():
   h,path=line.split();q=P(path);shutil.copyfile(q,q.name);assert sha(P(q.name))['.']==h
  restore()
'''
s+=a[a.index('  cmd='):a.index('     if t and live and g.i==50')].replace('5000000000','11000000000').replace('t and live and g.i%500','t and g.i%100')
s+=a[a.index('   rc=proc.wait'):a.index('   a=rows(force)')]
s+='''   a=rows(force);end=g.t;assert abs(end-166.088280061)<1e-7 and len(a)==g.i+1 and a[0][0]==160 and a[-1][0]==end and 0<g.co<=.8
   names=package()
   with open('roi.log','w') as log:sp.run(['python3','-B','roi.py']+names,stdout=log,stderr=sp.STDOUT,timeout=550,check=True)
 except Exception:traceback.print_exc();rc=91
 finally:
  out=P('report');code=collect(out,rc,end)
  for name in ('packages.sha256','roi.npz'):
   if P(name).exists():shutil.copyfile(name,out/name)
  send(out,'report');print('base',code,g.i,g.co,flush=True)
 assert not code
'''
s+=a[a.index("if __name__=='__main__'"):a.index(' old=rows(source')].replace('cwd=str(source)','cwd=str(home)')+' run()\n'
(d/'worker.py').write_text(s);shutil.copyfile('roi.py',d/'roi.py')
hashfile=lambda f:hashlib.sha256(f.read_bytes()).hexdigest()
manifest=d/'inputs.sha256';manifest.write_text(''.join(hashfile(f)+'  '+str(f.relative_to(d))+'\n' for f in sorted(d.rglob('*')) if f.is_file()))
(d/'EXPERIMENT_CARD.md').write_text(P('EXPERIMENT_CARD.md').read_text().replace('④ 未提交。','③ A基准场配置 '+str(manifest.resolve())+' SHA256 '+hashfile(manifest)+'；只续算无扰一周期，64个双分区完整二阶场与裁区数据全齐、Co≤0.8、求解正常才验收。\n④ 未提交。CO-350d2d06 #89bb0404-A，2核2小时。'))
