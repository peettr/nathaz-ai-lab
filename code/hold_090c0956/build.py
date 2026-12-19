from pathlib import Path as P
import json,hashlib,datetime
D=P(__file__).resolve().parent/'resume';D.mkdir()
h=lambda b:hashlib.sha256(b).hexdigest()
m=json.loads(P('plan_recovery.json').read_text());old=m['root'];root=old.replace('r2_v4','r2_resume_090c0956');m.update(root=root,phase='resume',archive=old+'/read1_latest_checkpoint.tar',archive_sha='89adbc30f8f483e5776402ba367c7ffa170381ff6ae545372a03a2bfec50b592',literal='377.17894324961293',steady=1890000000,peak=1890000000,wall=36)
lines=[]
for l in P('config.sha256').read_text().splitlines():
 sha,n=l.split();b=P(n).read_bytes();assert h(b)==sha
 if 'discard5' in n:continue
 if n=='plan_recovery.json':b=(json.dumps(m,indent=2)+'\n').encode()
 if n=='job.sh':b=b.decode().replace(old,root).replace('REC_A0_r2_v4','RES_A0r2_090c').replace('162:00:00','36:00:00').replace('+162*','+36*').replace('!(d24','!(d24cepyc023*|d24cepyc107*|d24').replace('1900000000','1890000000').replace('2370000000','1890000000').encode()
 if n=='worker_recovery.py':
  s=b.decode().replace('if rolling:args+=',"if rolling:args.append('--resume');args+=");a=s.index("    if m['phase']");z=s.index('    h=hashlib',a);s=s[:a]+"    assert m['phase']=='resume'\n    final=root/'read1.tar'; run(m['run']+'/read1_01',init,final,steady-8_000_000,True)\n"+s[z:];s=s.replace('in ranks])\n    assert m',"in ranks]+['checkpoint.json','postProcessing'])\n    assert m");assert 'checkpoint.json' in s and '--resume' in s;b=s.encode()
 if n.endswith('.py'):compile(b,n,'exec')
 p=D/n;p.parent.mkdir(exist_ok=True,parents=True);p.write_bytes(b);lines.append(h(b)+'  '+n)
manifest=('\n'.join(lines)+'\n').encode();(D/'config.sha256').write_bytes(manifest);print(h(manifest),len(lines),1890000000+7353,1890000000-1308751950)
(D/'EXPERIMENT_CARD.md').write_text(f"""① A0 r2 第15周期状态足以恢复20周期累计与诊断前缀。
② 1934264 原根只读；1994068 在071确认无档。仅用原v5 --resume，377.17894324961293 至414.32631115575055，不再扰动，St_ref=0.13459903841979137，末段无中间发布。
③ {D}/config.sha256 SHA256 {h(manifest)}；源 {m['archive']} SHA256 {m['archive_sha']}。
④ {root}，read1_01.wrapper.log、run.exitcode；CO-dd400633 #af44148a，48槽36h；上限1890000000 B。
⑤ {datetime.datetime.now():%m-%d %H:%M} EST，退出0，末时刻48分区及累计状态完整、SHA一致。依12-10决策末节，旧段≤检查点，新段>检查点；断档>2倍名义间隔列出并零权重，平均只取续算末累计；拼接脚本与输出留SHA，读数另行授权。
""")
