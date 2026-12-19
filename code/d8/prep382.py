from pathlib import Path as P
import datetime,json,hashlib,sys,os,subprocess
old=P('b04_965efe13_09');idx=int(sys.argv[1]);assert 0<=idx<=4
cfg=json.loads((old/'upload/d8_config.json').read_text());b=cfg['batches'];b['b06']+=b.pop('b07');assert len(set(tuple(k) for v in b.values() for k in v))==25
for batch in (['b04'] if idx else ['b04','b05','b06']):
 d=P(batch+'_382ce30a_'+str(idx));d.mkdir();(d/'.nopublish').touch();u=d/'upload';u.mkdir();session='qtl-l2631-d8-'+batch+'-382-'+str(idx)+'-t4'
 def put(n,t):
  with (d/n).open('x') as f:f.write(t)
 def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
 def sums(ps):return ''.join(sha(p)+'  '+p.name+'\n' for p in sorted(ps))
 for p in (old/'upload').iterdir():
  if batch=='b04' or p.name not in ['worker_d8.py','d8_config.json']:os.link(p,u/p.name)
 if batch!='b04':
  arm=b[batch][0][0];w=(old/'upload/worker_d8.py').read_text().replace("sys.argv[1]=='b04' and arm in ('A2','A3')",f"sys.argv[1]=='{batch}' and arm=='{arm}'")
  put('upload/worker_d8.py',w);cfg['staged_sha256']['worker_d8.py']=sha(u/'worker_d8.py');put('upload/d8_config.json',json.dumps(cfg,indent=2)+'\n')
 keys=[a.lower()+'_seed'+str(s) for a,s in b[batch]];print(batch,keys,session,flush=True)
 check=(old/'check.py').read_text().replace('b04',batch).replace("[['A2',37],['A2',53],['A2',71],['A3',11]]",repr(b[batch])).replace('49.02590+48*1.32','170')
 put('check.py',check);put('uploads.sha256',sums(u.iterdir()))
 if batch=='b04':assert (d/'uploads.sha256').read_bytes()==(old/'uploads.sha256').read_bytes()
 a=(old/'archive_p14.py').read_text().replace('qtl-l2631-d8-b04-r3-t4',session).replace("['a2_seed37','a2_seed53','a2_seed71','a3_seed11']",repr(keys));put('archive_p14.py',a)
 f=P('b03_87720234/backup_d9a696b2/fallback.py').read_text().replace('qtl-l2631-d8-b03-r7-t4',session).replace("['a1_seed53','a1_seed71','a2_seed11','a2_seed23']",repr(keys)).replace("root=P(__file__).resolve().parent; ev=root.parent/'evidence'","root=ev=P('evidence').resolve()").replace("root/'lock'","root/'standby.lock'").replace('guard();print(time.time()',"guard();lock2=(root/'lock').open('a');fcntl.flock(lock2,fcntl.LOCK_EX|fcntl.LOCK_NB);print(time.time()")
 f=f[:f.index('    for k in ' ,f.index('def main():'))]+a[a.index('    for k in ',a.index('def main():')):];put('backup.py',f);compile(f,'backup','exec');compile(a,'primary','exec')
 s=(old/'launch.sh').read_text().replace('qtl-l2631-d8-b04-r3-t4',session).replace('965efe13','382ce30a').replace('b04 A2/37 A2/53 A2/71 A3/11',batch+' '+' '.join(keys)).replace("'b04'",repr(batch)).replace('$count -eq 1','$count -ge 0')
 s=s[:s.index('[[ $listing ==')]+'''[[ $listing != *l2631* && $listing != *gpu-t4-s-usw4b1-3btu1q9p754j7* ]]
printf '%s' "$listing" | python3 -c 'import sys; a=[x for x in sys.stdin if "Hardware:" in x]; assert len(a)==int(sys.argv[1]) and all("Hardware: CPU" in x for x in a)' "$count"
'''+s[s.index('start=$(date'):]
 s=s.replace('in (["0","1"],["1","2"],["2","3"],["3","4"])','in [[str(i),str(i+1)] for i in range(100)]').replace('# Independent deadline','python3 -Bu backup.py > evidence/backup.log 2>&1 &\nprintf "%s\\n" "$!" > evidence/backup.pid\n# Independent deadline')
 if batch!='b04':s=s.replace('sha256sum -c host.sha256','test -s budget_and_release.confirmed || exit 8\nsha256sum -c host.sha256')
 put('launch.sh',s);put('host.sha256',sums(d/k for k in ['launch.sh','archive_p14.py','backup.py','uploads.sha256','check.py']))
 put('EXPERIMENT_CARD.md',f'① D8 条件嵌入 SWA 复现和归档。\n② 串行 {keys}，沿用r7，VM无rclone，p14双归档；b06含原b07，若时限不足按已归档键拆分续接。\n③ upload/d8_config.json {sha(u/"d8_config.json")}\n④ {session} controller.log evidence/ /content/l2631_d8/worker.log。开账76.4759，按b03推算累计103.9259、131.3759、165.6884；160报170停，后批实账再核。\n⑤ {datetime.datetime.now().astimezone().isoformat()} 原判据每键40 epoch，10 SWA，评估2894，本地六件Drive五件摘要一致及ACK，正常停机。\n')
 with (d/'checked.txt').open('x') as out:subprocess.run(['bash','-ec','bash -n launch.sh; sha256sum -c host.sha256; python3 -B check.py'],cwd=d,stdout=out,check=True)
 print((d/'checked.txt').read_text().splitlines()[-1])
