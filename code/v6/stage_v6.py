from pathlib import Path
import hashlib, shutil, json, difflib, tarfile
A=Path(__file__).resolve().parent
P=Path.home()/'luw_tmp/voxfix_f73ef7e0/v6'
V=P.with_name('v5'); V4=P.with_name('v4')
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
orig=(V/'controller.py').read_text()
s=orig
def sub(a,b):
 global s
 assert s.count(a)==1,a
 s=s.replace(a,b,1)
sub("C={'D': ('D',), '3H': ('BG_3H',), 'A': ('A_dx2', 'A_dx4')}[GROUP]; RATE=6.81; CAP={'D': 7.0, '3H': 3.0, 'A': 3.0}[GROUP]; NEED={'D': 3150, '3H': 1330, 'A': 1340}[GROUP]", "C={'3H': ('BG_3H',), 'A': ('A_dx2', 'A_dx4')}[GROUP]; RATE=8.0; CAP=3.5; NEED={'3H': 1330, 'A': 1340}[GROUP]")
sub("s=re.sub(r'colab-runtime-proxy-token=[已隐去]','colab-runtime-proxy-token=[已隐去]',p.stdout+'\\n'+p.stderr)","s=redact(p.stdout+'\\n'+p.stderr)")
start=s.index('def session('); end=s.index(" code=r/'exec.py'",start)
s=s[:start]+'''def redact(s):
 s=re.sub(r'(https?://[^\\s?\\\"\\\']+)\\?[^\\s\\\"\\\']+',r'\\1?[REDACTED]',s)
 return re.sub(r'colab-runtime-proxy-token=[已隐去]','colab-runtime-proxy-token=[已隐去]',s)

def save(p,d):
 t=p.with_suffix('.tmp');t.write_text(json.dumps(d)+'\\n');os.replace(t,p)

def global_read(until):
 while time.time()<until:
  try:return ok('sessions',timeout=18)
  except Exception as ex:log('global_probe_retry',error=redact(str(ex))[-400:]);time.sleep(8)
 raise TimeoutError('global sessions not verified by reconciliation deadline')

def session(idx,gpu,remaining,window_end):
 name=f'luw-vox-v6-53d2fdfd-b{GROUP.lower()}-{idx:02d}-{gpu.lower()}'
 r=P/f'batch{GROUP}_attempt_{idx:02d}_{gpu}'; conf=r/'session.json'; state=r/'owned.json'; receipt=r/'outcome.json'
 remote='/content/'+name; acked={}; sent=set(); final=None; has_worker=False
 if receipt.exists():
  q=json.loads(receipt.read_text());return q['outcome'],q['cu']
 if not r.exists():
  view=global_read(window_end);assert name not in view
  if time.time()>=window_end:return 'expired',0.
  r.mkdir();conf.write_text('{}\\n')
  (r/'.colab_owner').write_text('#53d2fdfd '+name+'\\n')
  started_call=time.time();hard=started_call+remaining/RATE*3600
  save(r/'allocation.json',dict(started_call=started_call,hard=hard,gpu=gpu,name=name))
  try:rc,s=cli('new','-s',name,'--gpu',gpu,conf=conf,timeout=100)
  except Exception as ex:rc,s=-1,redact(str(ex))
  if rc:
   refused=re.search(r'(?<!\\d)(503|412|429)(?!\\d)|Service Unavailable|Allocation refused|Precondition Failed|Backend rejected accelerator',s,re.I)
   if refused and name not in global_read(max(window_end,time.time()+120)) and json.loads(conf.read_text())=={}:
    save(receipt,dict(outcome='refused',cu=0));return 'refused',0.
   log('ambiguous_new',name=name,error=s[-550:])
  else:log('new_returned',name=name,gpu=gpu)
 if not state.exists():
  alloc=json.loads((r/'allocation.json').read_text());started_call,hard=alloc['started_call'],alloc['hard']
  m=re.search(r'gpu-[a-z0-9]+-[a-z0-9-]+',conf.read_text());endpoint=m.group(0) if m else None
  if not endpoint:
   view=global_read(time.time()+120)
   if name not in view and json.loads(conf.read_text())=={}:
    raise RuntimeError(f'ambiguous allocation without endpoint: {name}; no repeat')
   raise RuntimeError(f'owned endpoint could not be resolved: {name}; no repeat')
  created=time.time();save(state,dict(endpoint=endpoint,created=created,watch=created+900,started_call=started_call,hard=hard))
 q=json.loads(state.read_text());endpoint,created,watch,started_call,hard=[q[k] for k in ('endpoint','created','watch','started_call','hard')]
 cut=hard-75
 log('owned',name=name,endpoint=endpoint,gpu_requested=gpu,creation_observed_epoch=created,hard=hard,worker_cut=cut)
''' +s[end:]
sub("if (r/n).is_file()])))", "if (r/n).is_file()])))") if False else None
sub("  # Full batch solver/VTK allowances and fixed overhead; guard also runs before new.\n  margin=cut-time.time()-(NEED+35)\n  log('controller_budget',margin_s=margin,rate_nominal=5.4,rate_upper=RATE); assert margin>0\n  ok('upload','-s',name,P/f'payload_{GROUP}.tar.gz',remote+'.tar.gz',conf=conf,timeout=75)\n  bundle_sha=sha(P/f'payload_{GROUP}.tar.gz')", "  bundle_sha=sha(P/f'payload_{GROUP}.tar.gz')")
sub("(r/'owner').write_text('#30fab910 '+{name!r})", "(r/'owner').write_text('#53d2fdfd '+{name!r})")
sub("f=(r/'run.log').open('x')\np=subprocess.Popen([sys.executable,'-u',str(r/'payload/worker.py')", "w=r/'payload/worker.py'; original=w.read_bytes(); assert hashlib.sha256(original).hexdigest()=={WORKER_SHA!r}\nneedle={OLD_GATE!r}; updated=original.decode(); assert updated.count(needle)==1\nruntime=w.with_name('worker_runtime_v6.py'); runtime.write_text(updated.replace(needle,{NEW_GATE!r},1)); assert hashlib.sha256(runtime.read_bytes()).hexdigest()=={RUNTIME_SHA!r}\nf=(r/'run.log').open('x')\np=subprocess.Popen([sys.executable,'-u',str(runtime)")
sub("str(cut)!r},{GROUP!r}],stdin=", "str(cut)!r},{GROUP!r}],env=dict(os.environ,LUW_EXPECT_GPU={gpu!r}),stdin=")
start=s.index('  launch_time='); end=s.index('  while time.time()<cut:',start)
s=s[:start]+'''  # The runtime root is exclusive and launch is never blindly replayed.
  if not (r/'launch.intent').exists():
   while time.time()<min(watch,cut):
    margin=cut-time.time()-(NEED+35)
    log('controller_budget',margin_s=margin,rate_upper=RATE)
    if margin<=0:break
    try:ok('upload','-s',name,P/f'payload_{GROUP}.tar.gz',remote+'.tar.gz',conf=conf,timeout=min(45,max(1,margin+30)));break
    except Exception as ex:log('upload_retry',error=redact(str(ex))[-400:]);time.sleep(4)
   else:margin=0
   if margin>0 and cut-time.time()>NEED:
    (r/'launch.intent').touch(exist_ok=False)
    try:rex(launch,35)
    except Exception as exc:log('launch_ambiguous',error=redact(str(exc))[-350:])
  if (r/'launch.intent').exists():
   try:
    keep=sp.run([str(KA),'--config',str(conf),'-s',name,'--log',remote+'/run.log','--until-marker',remote+'/run.done','--pull',remote+'/run.log:'+str(r/'remote_progress.log'),'--max-hours','1','--no-remind','--detach'],capture_output=True,text=True,timeout=20)
    log('keepalive',rc=keep.returncode)
   except Exception as exc:log('keepalive_error_manual_exec_poll_continues',error=redact(str(exc)))
''' +s[end:]
sub("   if not has_worker and time.time()>=watch:break", "   if not has_worker and not (r/'worker.observed').exists() and time.time()>=watch:break")
sub("    st=status();has_worker=has_worker or st['started']", "    st=status();has_worker=has_worker or st['started'] or (r/'worker.observed').exists()\n    if has_worker:(r/'worker.observed').touch()")
sub("     h,_=acked[c]; rex(", "     if c in sent:continue\n     h,_=acked[c]; rex(")
sub("t.replace(p)\",15)\n    if st['terminal'] and set(st['ready'])<=acked.keys():", "t.replace(p)\",15); (r/f'{c}.host_ack').write_text(h+'\\n'); sent.add(c)\n    if st['terminal'] and set(st['ready'])<=sent and (st['terminal'][0]!='run.done' or sent==set(C)):")
sub("   except Exception as exc:log('probe_or_handoff_retry',error=repr(exc)[-450:])", "   except Exception as exc:log('probe_or_handoff_retry',error=redact(repr(exc))[-450:])")
sub("  if final and time.time()+23<hard:", "  if time.time()+23<cut and (r/'launch.intent').exists():")
sub("     if time.time()+38>=hard:break", "     if time.time()+16>=cut:break")
sub("    for n in ('device_compile.log','device.log','build.log','memory_probe.log'):", "    for n in ('device.log','device_compile.log','build.log'):")
sub("CU_estimate=dt*5.4/3600", "CU_since_creation_observed=dt*RATE/3600")
sub("  sp.run(['systemctl','--user','stop','colab-keepalive-'+name],timeout=12,check=False)\n  orphan=sp.run([str(ORPHANS)],capture_output=True,text=True,timeout=30);log('colab_orphans',rc=orphan.returncode,out=orphan.stdout[-1000:])", "  try:sp.run(['systemctl','--user','stop','colab-keepalive-'+name],timeout=12,check=False)\n  except Exception as ex:log('keepalive_stop_error',error=redact(str(ex)))\n  orphan_ok=False\n  try:\n   orphan=sp.run([str(ORPHANS)],capture_output=True,text=True,timeout=30);orphan_ok=orphan.returncode==0 and endpoint not in orphan.stdout;log('colab_orphans',rc=orphan.returncode,out=redact(orphan.stdout)[-1000:],owned_endpoint_absent=orphan_ok)\n  except Exception as ex:log('orphans_error',error=redact(str(ex)))")
sub("if released:(r/'released').touch()", "if released and orphan_ok:(r/'released').touch()")
sub("or r.glob", "or r.glob") if False else None
sub("*r.glob('*.ack.json'),*r.glob('run.*'),*r.glob('*.log')", "*r.glob('*.ack.json'),*r.glob('*.host_ack'),*r.glob('run.*'),*r.glob('*.log')")
start=s.index(' if not has_worker and not acked:');end=s.index("if __name__",start)
s=s[:start]+''' outcome=('watchdog' if not has_worker and not (r/'worker.observed').exists() else
          'done' if final=='run.done' and sent==set(C) and all(v[1] for v in acked.values()) else 'failed')
 save(receipt,dict(outcome=outcome,cu=upper));return outcome,upper

def main():
 lock=(P/'controller.lock').open('a'); fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
 assert all(sha(P/f)==h for f,h in json.loads((P/'PREFLIGHT_SEAL.json').read_text()).items())
 win=P/'window.json'; used=0.
 if not win.exists():save(win,dict(start=time.time()))
 end=json.loads(win.read_text())['start']+28800
 for i in range(1,26):
  pause=P/f'round_{i-1:02d}.json'
  if pause.exists():
   next_at=json.loads(pause.read_text())['next_at']
   while time.time()<min(next_at,end):time.sleep(min(30,max(0.01,min(next_at,end)-time.time())))
  for gpu in ('A100','G4'):
   r=P/f'batch{GROUP}_attempt_{i:02d}_{gpu}'
   if not r.exists() and time.time()>=end:return 1
   left=(CAP-used)/RATE*3600
   log('preallocation_budget',seconds_available=left,seconds_required=NEED+110,margin_s=left-(NEED+110),gpu=gpu,round=i)
   if not r.exists() and left<=NEED+110:
    log('budget_cannot_fit_retry',remaining_seconds=left);return 3
   outcome,spent=session(i,gpu,CAP-used,end);used+=spent
   log('attempt_terminal',gpu=gpu,round=i,outcome=outcome,total_CU_upper=used)
   if outcome=='done':return 0
   if outcome in ('failed','expired'):return 2
   if outcome=='watchdog':break
  p=P/f'round_{i:02d}.json'
  if not p.exists():save(p,dict(next_at=time.time()+1200))
 return 1
''' +s[end:]
old="        assert 'A100' in (ev/'device.log').read_text()"
new="""        names=(ev/'device.log').read_text()
        expected=os.environ['LUW_EXPECT_GPU']
        assert (expected=='A100' and 'A100' in names) or (expected=='G4' and 'RTX PRO 6000' in names and 'Blackwell' in names), (expected,names)"""
worker=(V/'payload/worker.py').read_text(); assert worker.count(old)==1
runtime=worker.replace(old,new,1)
globals_code=f'OLD_GATE={old!r}\nNEW_GATE={new!r}\nWORKER_SHA={hashlib.sha256(worker.encode()).hexdigest()!r}\nRUNTIME_SHA={hashlib.sha256(runtime.encode()).hexdigest()!r}\n'
s=globals_code+s
compile(s,'controller.py','exec');compile(runtime,'worker_runtime_v6.py','exec')
manifest=json.loads((A.parent/'v5/V4_V5_SHA256.json').read_text()); plan=json.loads((V/'payload/MANIFEST.json').read_text())
P.mkdir(exist_ok=True)
for group,cases in [('3H',['BG_3H']),('A',['A_dx2','A_dx4'])]:
 archive=V/f'payload_{group}.tar.gz'; assert sha(archive)==manifest[group]['v5']
 with tarfile.open(archive) as t:
  expected=manifest[group]['archive_member_hashes']; actual={m.name:hashlib.sha256(t.extractfile(m).read()).hexdigest() for m in t if m.isfile()};assert expected==actual
 for c in cases: assert sha(Path(plan['cases'][c]['baseline']))==plan['cases'][c]['baseline_sha']
 q=P/group;q.mkdir(exist_ok=True);assert not (q/'window.json').exists();a=A/group;a.mkdir(exist_ok=True);(q/'archive_path').write_text(str(a)+'\n');shutil.copy2(archive,q/archive.name);(q/'payload').mkdir(exist_ok=True);shutil.copy2(V/'payload/MANIFEST.json',q/'payload/MANIFEST.json')
 (q/'controller.py').write_text(s);(a/'controller.py').write_text(s)
 seal={x:sha(q/x) for x in ('controller.py','archive_path','payload/MANIFEST.json',archive.name)}
 for dest in (q,a):(dest/'PREFLIGHT_SEAL.json').write_text(json.dumps(seal,indent=2)+'\n')
 (a/'EXPERIMENT_CARD.md').write_text(f'# C38.2 v6 — {group}\n\nHypothesis: corrected voxels pass native gates and permit a mask-registered comparison to the released point table.\nChange: voxel correction v2 relative to published baseline; physics/decks and upload SHA identical to v5. Runtime-only worker overlay accepts the requested device family.\nConfig: {archive.name} SHA256 {seal[archive.name]}; frozen cases: {cases}.\nRoot: {q}; controller logs in this root; rc-longjob receipts recorded separately.\nCriteria frozen before allocation: three native-mask checks before stepping, unique maximum IoU before velocity reads, signed pointwise differences, local verified ZIP and host ACK, exact owned endpoint release. 8 h allocation window; 3.5 CU group cap at 8 CU/h.\n')
(A/'CONTROLLER_V5_V6.diff').write_text(''.join(difflib.unified_diff(orig.splitlines(True),s.splitlines(True),fromfile='v5/controller.py',tofile='v6/controller.py')))
(A/'WORKER_RUNTIME_OVERLAY.diff').write_text(''.join(difflib.unified_diff(worker.splitlines(True),runtime.splitlines(True),fromfile='worker.py',tofile='worker_runtime_v6.py')))
print('v6 stage sealed, archives and baseline hashes verified',P)
