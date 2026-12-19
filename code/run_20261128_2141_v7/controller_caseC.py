#!/usr/bin/env python3
"""Bounded A100-only Case C controller. Run once via rc-longjob; do not relaunch."""
import hashlib,json,os,pathlib,re,subprocess,sys,time,traceback,zipfile
P=pathlib.Path(__file__).resolve().parent
SPOOL=pathlib.Path.home()/'luw_tmp/run_20261128_2141_v7_runtime';SPOOL.mkdir(parents=True,exist_ok=True)
LOG=SPOOL/'controller.log';STATE=SPOOL/'state.json'
BASE=['colab','--auth','oauth2'];CASES=('0D','1D','2D');RATE=6.81
WINDOW_FILE=SPOOL/'window.json'
if WINDOW_FILE.exists():
 WINDOW_START=float(json.loads(WINDOW_FILE.read_text())['start'])
else:
 WINDOW_START=time.time();WINDOW_FILE.write_text(json.dumps({'start':WINDOW_START}))
WINDOW_END=WINDOW_START+4*3600

def sha(p):
 h=hashlib.sha256()
 with open(p,'rb') as f:
  for b in iter(lambda:f.read(1<<20),b''):h.update(b)
 return h.hexdigest()

def log(event,**data):
 entry={'epoch':time.time(),'event':event,**data}
 with LOG.open('a') as f:f.write(json.dumps(entry,ensure_ascii=False)+'\n');f.flush()
 STATE.write_text(json.dumps(entry,indent=2,ensure_ascii=False))

def cli(args,config=None,timeout=100,check=True):
 cmd=BASE+(['--config',str(config)] if config else [])+args
 log('cli_call',command=cmd[:4]+[x for x in cmd[4:] if not str(x).startswith('rcx1.')])
 p=subprocess.run(cmd,capture_output=True,text=True,timeout=timeout)
 output=(p.stdout+'\n'+p.stderr)
 output=re.sub(r'colab-runtime-proxy-token=[已隐去]','colab-runtime-proxy-token=[已隐去]',output)
 log('cli_return',args=args[:3],exit=p.returncode,output=output[-850:])
 if check and p.returncode:raise RuntimeError(output[-900:])
 return output

def attempt(number):
 global RATE
 tag=f'c38-casec-v7-{number:02d}'
 name='luw-'+tag;remote='/content/'+tag
 root=P/f'attempt_{number:02d}'
 root.mkdir(exist_ok=False)
 (root/'.colab_owner').write_text('delegation #8e009251 researchos-uwind-luw '+name+'\n')
 config=SPOOL/f'sessions_{number:02d}.json';config.write_text('{}\n')
 assert name not in cli(['sessions'])
 start_call=time.time();log('allocation_attempt',attempt=number,name=name)
 try:output=cli(['new','-s',name,'--gpu','A100'],config,timeout=150)
 except RuntimeError as ex:
  if any(x in str(ex) for x in ('503','412','Service Unavailable','Precondition Failed','Allocation refused','Backend rejected accelerator')):
   listed=cli(['sessions'])
   assert name not in listed, 'ambiguous assignment after definite refusal'
   log('allocation_refused',attempt=number,name=name,details=str(ex)[-500:])
   return False
  raise
 created=time.time();rate=RATE
 def find_endpoint(value):
  if isinstance(value,str):
   m=re.search(r'gpu-a100-[a-z0-9-]+',value)
   return m.group(0) if m else None
  if isinstance(value,dict):
   return next((x for v in value.values() if (x:=find_endpoint(v))),None)
  if isinstance(value,list):
   return next((x for v in value if (x:=find_endpoint(v))),None)
  return None
 endpoint=find_endpoint(json.loads(config.read_text()))
 log('owned_endpoint',name=name,endpoint=endpoint)
 for rx in (r'([\d.]+)\s*CU\s*/\s*(?:hr|h|hour)',r'([\d.]+)\s*compute units\s*/\s*(?:hr|h|hour)'):
  m=re.search(rx,output,re.I)
  if m:rate=max(rate,float(m.group(1)))
 RATE=rate
 # All three cases, upload/build/extraction/download/stop are under one task-wide cap.
 deadline=created+(3.05/rate)*3600
 log('allocated',attempt=number,name=name,output=output[-1000:],creation_epoch=created,rate_estimate=rate,deadline=deadline)
 started=False;verified=[];stopped=False;safe_to_stop=True;launch_attempted=False
 try:
  assert time.time()+240<deadline
  uploaded=[(P/'payload'/f'part_{i:03d}',f'/content/part_{i:03d}') for i in range(13)]
  uploaded+= [(P/'payload'/name,f'/content/{name}') for name in
              ['STAGING.json','source_hashes.json','stub_solver.py',
               *[f'caseC_{c}.tar.gz' for c in CASES],*[f'caseC_{c}_points.csv' for c in CASES]]]
  uploaded+= [(P/name,f'/content/{name}') for name in ('remote_caseC.py','extract_caseC.py','patch_scalar_mean.py','v4_alignment.py')]
  for local,target in uploaded:
   assert local.is_file() and time.time()+230<deadline,(local,'budget')
   cli(['upload','-s',name,str(local),target],config,timeout=130)
  log('uploads_complete',files=len(uploaded))
  # A probe timeout is ambiguous; never stop a live worker merely because exec timed out.
  try:
   probe=cli(['exec','-s',name,'-f',str(P/'probe_gpu.py')],config,timeout=90)
   assert 'GPU_A100_OK' in probe,probe[-700:]
  except (subprocess.TimeoutExpired,RuntimeError) as ex:
   log('gpu_probe_ambiguous',error=str(ex)[-700:]);status=cli(['status','-s',name],config,timeout=90,check=False)
   assert name in cli(['sessions']),status
   probe=cli(['exec','-s',name,'-f',str(P/'probe_gpu.py')],config,timeout=90)
   assert 'GPU_A100_OK' in probe,probe[-700:]
  assert time.time()+250<deadline
  safe_to_stop=False;launch_attempted=True
  try:launch=cli(['exec','-s',name,'-f',str(P/'launch_caseC.py'),
                  '--env',f'CASEC_REMOTE_ROOT={remote}',
                  '--env',f'CASEC_DEADLINE_EPOCH={deadline}'],config,timeout=100)
  except subprocess.TimeoutExpired as ex:
   log('launch_ambiguous',error=str(ex)[-400:]);launch=''
  log('launch_result',output=launch[-800:])
  keep=[str(pathlib.Path.home()/'bin/colab-keepalive'),'--config',str(config),'-s',name,
        '--log',remote+'/run.log','--proc','remote_caseC.py','--until-marker',remote+'/run.done',
        '--pull',remote+'/run.log:'+str(root/'progress.log'),
        '--final-pull',remote+'/run.log:'+str(root/'final'),
        '--expect-hours','1','--max-hours','1','--no-remind','--detach']
  daemon=subprocess.run(keep,capture_output=True,text=True,timeout=100)
  log('keepalive',exit=daemon.returncode,output=(daemon.stdout+daemon.stderr)[-900:])
  assert daemon.returncode==0,'keepalive not armed'
  last_seen=created;failures=0
  while time.time()+125<deadline:
   try:
    status=cli(['exec','-s',name,'-f',str(P/'check_caseC.py'),
                '--env',f'CASEC_REMOTE_ROOT={remote}'],config,timeout=90)
    failures=0
   except (RuntimeError,subprocess.TimeoutExpired) as ex:
    failures+=1;log('read_only_probe_error',count=failures,error=str(ex)[-500:])
    if not started and time.time()-created>900:
     safe_to_stop=True
     raise RuntimeError('15-minute worker ACK watchdog expired; probes unavailable')
    if failures>=3:
     view=cli(['sessions'],timeout=90,check=False)
     log('global_reconcile',view=view[-800:])
     if name not in view:raise RuntimeError('session absent; preserve any host-verified partials')
    time.sleep(20);continue
   log('progress',detail=status[-1000:])
   if 'WORKER_ACK True' in status:started=True
   if not started and time.time()-created>900:
    safe_to_stop=True
    raise RuntimeError('15-minute worker ACK watchdog expired')
   for c in CASES:
    if c in verified or f'CASE_{c}_READY True' not in status:continue
    local=root/f'{c}_result.zip';acklocal=root/f'{c}.ack.json'
    cli(['download','-s',name,remote+f'/evidence/{c}_result.zip',str(local)],config,timeout=170)
    cli(['download','-s',name,remote+f'/evidence/{c}.ack.json',str(acklocal)],config,timeout=100)
    ack=json.loads(acklocal.read_text());assert ack['case']==c and sha(local)==ack['zip_sha256']
    with zipfile.ZipFile(local) as z:
     assert z.testzip() is None
     csvname=f'caseC_{c}_pointvalues.csv';rows=z.read(csvname).decode().splitlines()
     assert len(rows)==121 and hashlib.sha256(z.read(csvname)).hexdigest()==ack['csv_sha256']
     meta=json.loads(z.read('extraction.json'))
     assert meta['point_count']==120 and meta['selected_offset_xy_m']==[2,2]
     assert meta['csv_sha256']==ack['csv_sha256']
    verified.append(c);log('host_verified_case',case=c,ack=ack)
   if 'done True' in status:
    assert set(verified)==set(CASES),(verified,status[-700:])
    safe_to_stop=True
    log('all_verified',cases=verified,estimate_CU=(time.time()-created)*rate/3600)
    break
   if 'failed True' in status:
    safe_to_stop=True
    raise RuntimeError('worker failure: '+status[-1300:])
   time.sleep(25)
  else:log('deadline_or_no_done',verified=verified)
  assert set(verified)==set(CASES),'incomplete; partial evidence preserved'
  return True
 finally:
  # Unknown launch/probe state is never a stop verdict. Keep read-only probes alive
  # until the absolute CU deadline or a verified terminal marker.
  if launch_attempted and not safe_to_stop and time.time()<deadline-125:
   log('ambiguous_worker_state_hold_until_deadline',name=name,verified=verified)
   while time.time()<deadline-125:
    try:
     status=cli(['exec','-s',name,'-f',str(P/'check_caseC.py'),
                 '--env',f'CASEC_REMOTE_ROOT={remote}'],config,timeout=90,check=False)
     if 'failed True' in status or ('done True' in status and set(verified)==set(CASES)):
      safe_to_stop=True;break
    except BaseException as ex:log('safety_probe_error',error=str(ex)[-300:])
    time.sleep(min(60,max(1,deadline-125-time.time())))
  if safe_to_stop or time.time()>=deadline-125:
   pull=[('run.log','remote_run.log'),('run.failed','remote_failed.txt'),('build.log','remote_build.log'),('build_patched.log','remote_build_patched.log'),('evidence/0D_baseline_ground_diagnostic.json','0D_baseline_ground_diagnostic.json'),('evidence/flat_ground_fill_patch.json','flat_ground_fill_patch.json')]
   pull += [(f'evidence/{c}_{kind}.json',f'{c}_{kind}.json') for c in CASES for kind in ('ground_diagnostic','k10_diagnostic','registration_undecidable','geometry_gate','calibration')]
   for remote_file,local in pull:
    try:cli(['download','-s',name,remote+'/'+remote_file,str(root/local)],config,timeout=70)
    except BaseException as ex:log('log_pull_unavailable',file=remote_file,error=str(ex)[-150:])
   try:
    cli(['stop','-s',name],config,timeout=100)
    view=cli(['sessions'],timeout=90,check=False)
    stopped=name not in view and (endpoint is None or endpoint not in view)
    log('stop_reconciled',name=name,endpoint=endpoint,global_absent=stopped,global_view=view[-850:],
        creation_epoch=created,stop_epoch=time.time(),CU_upper=(time.time()-start_call)*rate/3600,
        CU_estimate=(time.time()-created)*rate/3600)
    orphan=subprocess.run([str(pathlib.Path.home()/'bin/colab-orphans')],capture_output=True,text=True,timeout=60)
    log('orphan_audit',exit=orphan.returncode,output=(orphan.stdout+orphan.stderr)[-800:])
    if endpoint and endpoint in (orphan.stdout+orphan.stderr):stopped=False
   except BaseException as ex:log('stop_error',name=name,error=str(ex)[-700:])
   if not stopped:raise RuntimeError('owned endpoint not confirmed released; escalate platform')

def main():
 # A reboot can safely resume only a definite allocation-refusal phase.
 # An assigned VM may survive a host reboot: never duplicate or stop it.
 prior=list(P.glob('attempt_[0-9][0-9]'))
 if LOG.exists():
  events=[json.loads(x) for x in LOG.read_text().splitlines() if x.strip()]
  if any(x['event'] in ('all_verified','controller_failed') and
         'allocation unavailable' not in x.get('trace','') for x in events):
   raise RuntimeError('prior controller terminal; no automatic replay')
  names={x.get('name') for x in events if x['event']=='allocated'}
  global_view=cli(['sessions'],timeout=90,check=False)
  if any(n and n in global_view for n in names):
   raise RuntimeError('previous owned VM may still be live: manual reconciliation required; no duplicate')
  if any(x['event']=='allocated' and not any(y['event']=='stop_reconciled' and
             y.get('name')==x.get('name') and y.get('global_absent') for y in events) for x in events):
   raise RuntimeError('previous endpoint not confirmed stopped: no automatic replay')
  log('reboot_resume_after_definite_stop',prior_attempts=len(prior))
 else:
  log('controller_started',window_end=WINDOW_END)
 next_index=max([int(x.name.split('_')[-1]) for x in prior],default=0)+1
 for index in range(next_index,14):
  if time.time()>=WINDOW_END:break
  try:
   if attempt(index):return
  except BaseException:
   log('attempt_error',attempt=index,error=traceback.format_exc()[-2200:]);raise
  next_time=min(WINDOW_START+index*1200,WINDOW_END)
  if next_time>time.time():time.sleep(next_time-time.time())
 raise RuntimeError('A100 allocation unavailable throughout 4-hour window')

if __name__=='__main__':
 try:main()
 except BaseException:
  log('controller_failed',trace=traceback.format_exc()[-3000:]);raise
