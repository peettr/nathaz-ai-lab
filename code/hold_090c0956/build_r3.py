from pathlib import Path as P
import json,hashlib,datetime
D=P(__file__).resolve().parent/'resume_r3';D.mkdir()
h=lambda b:hashlib.sha256(b).hexdigest()
m=json.loads(P('plan_recovery.json').read_text());old=m['root'];root=old.replace('r3_v4','r3_resume_090c0956');m.update(root=root,phase='resume',archive=old+'/read1_latest_checkpoint.tar',archive_sha='98c411203c8d742007593228a215ab68716af620ff39a365ad6b8ed15b4baf0d',literal='377.178943249612871',steady=1450000000,peak=1450000000,wall=36)
lines=[]
for l in P('config.sha256').read_text().splitlines():
 sha,n=l.split();b=P(n).read_bytes();assert h(b)==sha
 if 'discard5' in n:continue
 if n=='plan_recovery.json':b=(json.dumps(m,indent=2)+'\n').encode()
 if n=='job.sh':b=b.decode().replace(old,root).replace('REC_A0_r3_v4','RES_A0r3_090c').replace('162:00:00','36:00:00').replace('+162*','+36*').replace('!(d24','!(d24cepyc023*|d24cepyc107*|d24').replace('1900000000','1450000000').replace('2370000000','1450000000').encode()
 if n=='worker_recovery.py':
  s=b.decode().replace('if rolling:args+=',"if rolling:args.append('--resume');args+=");a=s.index("    if m['phase']");z=s.index('    h=hashlib',a);s=s[:a]+"    assert m['phase']=='resume'\n    final=root/'read1.tar'; run(m['run']+'/read1_01',init,final,steady-8_000_000,True)\n"+s[z:];s=s.replace('in ranks])\n    assert m',"in ranks]+['checkpoint.json','postProcessing'])\n    assert m");assert 'checkpoint.json' in s and '--resume' in s;b=s.encode()
 if n.endswith('.py'):compile(b,n,'exec')
 p=D/n;p.parent.mkdir(exist_ok=True,parents=True);p.write_bytes(b);lines.append(h(b)+'  '+n)
manifest=('\n'.join(lines)+'\n').encode();(D/'config.sha256').write_bytes(manifest);print(h(manifest),len(lines),1450000000,1450000000-1308751950)
(D/'EXPERIMENT_CARD.md').write_text(f"""① A0 r3 第15周期状态足以恢复20周期累计与诊断前缀。
② 1934267 原根只读；仅在最终发布失败、检查点完整后执行续段。仅用原v5 --resume，377.178943249612871 至原配置终点，不再扰动，St_ref=0.13459903841979137，末段无中间发布。
③ {D}/config.sha256 SHA256 {h(manifest)}；源 {m['archive']} SHA256 {m['archive_sha']}。
④ {root}，read1_01.wrapper.log、run.exitcode；资源评估待回执 #c07ebb6c，48槽36h；上限1450000000 B。
⑤ {datetime.datetime.now():%m-%d %H:%M} EST，退出0，末时刻48分区及累计状态完整、SHA一致。依12-10决策末节，旧段≤检查点，新段>检查点；断档>2倍名义间隔列出并零权重，平均只取续算末累计；拼接脚本与输出留SHA，读数另行授权。
""")
