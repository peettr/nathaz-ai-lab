from pathlib import Path as P
import json,hashlib,shutil,subprocess
out=P(__file__).resolve().parent
ref=out.parents[1]/'recovery_53022fa7/submit_10c08477/A2/r1_v4'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def check(p,n):subprocess.run(['sha256sum','-c','--quiet',n],cwd=p,check=True)
check(ref,'config.sha256')
assert sha(ref/'publish_v5.py')=='49e96e86c9e8d60639612d056c82e4f8c58db23b21d78d1f4a7213b527d274d8'
for i in range(1,4):
 r=f'r{i}'; run='B0_'+r; src=out.parent/r/'prep_1cac2cd0'; d=out/r
 check(src,'config.prep.sha256');assert sha(src/'config.prep.sha256') in (src/'EXPERIMENT_CARD.md').read_text()
 p=json.loads((src/'plan.json').read_text());st=str(p['st_ref']);assert st=='0.13459903841979137' and p['root'].endswith('/B0/'+r)
 d.mkdir();shutil.copytree(src/'B0/case',d/'B0/case');shutil.copyfile(src/'perturb.py',d/'perturb.py')
 for seg,k in [('discard5_01',5),('read1_01',20)]:
  s=src/'B0'/seg;c=json.loads((s/'segment.json').read_text());assert c['run']==run and c['dr'] and abs((c['end']-c['start'])*float(st)-k)<1e-7 and c['perturb']==(k==5);shutil.copytree(s,d/run/seg)
 for f in ['worker_recovery.py','run_replica_segment.py','publish_v5.py','rolling_v4.py','make_w2_production.py','seed_table.csv']:
  shutil.copyfile((src if f=='seed_table.csv' else ref)/f,d/f)
 m=dict(phase='chain',run=run,seed=int(p['seed']),mesh=p['precursor']+'/checkpoint40.tar',mesh_sha=p['archives']['checkpoint40.tar'],archive=str(P(p['root']).parent/'discard20_v4/discard20.tar'),archive_sha='dd469f59dd4c2f7949cd745ca33290c7d8188ebba119d08cb7358fa07951b692',literal='228.589471625',st_ref=st,steady=1900000000,peak=2370000000,root=p['root'],wall=162)
 (d/'plan_recovery.json').write_text(json.dumps(m,indent=2)+'\n')
 job=(ref/'job.sh').read_text().replace('A2/r1_v4','B0/'+r).replace('A2_r1_v4',run).replace('A2_r1/',run+'/').replace('A2/case','B0/case').replace('120:00:00','162:00:00').replace('120*3600','162*3600').replace('import numpy,','import numpy,perturb,')
 assert 'A2' not in job and p['library_sha256'] in job and m['root'] in job and '162*3600' in job
 (d/'job.sh').write_text(job);subprocess.run(['bash','-n','job.sh'],cwd=d,check=True)
 for f in d.glob('*.py'):compile(f.read_text(),str(f),'exec')
 (d/'config.sha256').write_text(''.join(f'{sha(f)}  {f.relative_to(d)}\n' for f in sorted(d.rglob('*')) if f.is_file()));check(d,'config.sha256')
 card=f'''R50.1 #ea944e84 B0/{r} 草案，未提交
① W2-40 同网格论文 Δ_R 与官方 Δmax 的五项差异按 v1.4 检验。
② B0，原种子 {p['seed']}，St_ref={st}，从 {m['archive']} SHA256 {m['archive_sha']} t={m['literal']} 弃5周期，统计20周期至 {c['end']}。v5 统计段滚动，低盘450e9暂停发布。
③ {d}/config.sha256 SHA256 {sha(d/'config.sha256')}；publish_v5.py {sha(d/'publish_v5.py')}。
④ {m['root']}；日志 read1_01.solver.log；hpc mpi-48 48，排除154、159–162；资源与作业号待补。
⑤ 2026-12-15 提交前按冻结v1.4：MPI和包装器正常结束、read1.tar摘要通过，末场48/48含重启字段、delta/fd、统计场及累计状态，力系数和测点齐全。稳态≤1.9e9、峰值≤2.37e9 B。
'''
 (out/(r+'.draft.md')).write_text(card);print(run,p['seed'],c['end'],sha(d/'config.sha256'))
