import importlib.util, os, sys, tempfile, shutil, pathlib, re, subprocess, time, json, types, hashlib
P=pathlib.Path.home()/'luw_tmp/voxfix_f73ef7e0/v6'; group=sys.argv[1]
os.environ['VOXFIX_BATCH']=group
spec=importlib.util.spec_from_file_location('v6',P/group/'controller.py'); m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
fixture=pathlib.Path(tempfile.mkdtemp(prefix='dry_'+group+'_',dir=P)); arch=fixture/'archive';arch.mkdir()
shutil.copy2(P/group/f'payload_{group}.tar.gz',fixture)
m.P=fixture;m.ARCH=arch;m.LO=fixture/'fixture.log'
stub=P.parent/'v4/stub.py';assert stub.is_file()
state={'probe_failed':False,'download_failed':False,'worker':None,'calls':[]}; endpoint='gpu-g4-s-fixture-001'; active=False

def cli(op,*a,conf=None,timeout=35):
 global active
 state['calls'].append(op)
 if op=='sessions': return 0,endpoint if active else ''
 if op=='new':
  gpu=a[-1]
  if gpu=='A100': return 1,'503 Service Unavailable'
  assert gpu=='G4';conf.write_text(json.dumps({'endpoint':endpoint}));active=True;return 0,'ready'
 if op=='upload': shutil.copy2(a[-2],fixture/pathlib.Path(a[-1]).name);return 0,'ok'
 if op=='download':
  if str(a[-2]).endswith('_result.zip') and not state['download_failed']:
   state['download_failed']=True;raise subprocess.TimeoutExpired('fixture download',timeout)
  src=pathlib.Path(str(a[-2]).replace('/content/',str(fixture)+'/')); shutil.copy2(src,a[-1]);return 0,'ok'
 if op=='exec':
  source=pathlib.Path(a[-1]).read_text().replace('/content/',str(fixture)+'/')
  if 'Popen' in source:
   source=source.replace("stdin=subprocess.DEVNULL", "stdin=subprocess.DEVNULL")
   source=source.replace(f"{group!r}],env=",f"{group!r},'--stub-solver',{(sys.executable+' '+str(stub))!r}],env=")
   assert '--stub-solver' in source
   env={};exec(source,env);state['worker']=env['p'];return 0,'ready'
  if 'CASEC_STATUS ' in source and not state['probe_failed']:
   state['probe_failed']=True;raise subprocess.TimeoutExpired('fixture probe',timeout)
  import contextlib, io
  out=io.StringIO()
  with contextlib.redirect_stdout(out):exec(source,{})
  return 0,out.getvalue()
 if op=='stop': active=False;return 0,'ok'
 raise AssertionError(op)
m.cli=cli
m.sp=types.SimpleNamespace(run=lambda *a,**kw:types.SimpleNamespace(returncode=0,stdout='assignments=0 orphans=0'))
m.time=types.SimpleNamespace(time=time.time,sleep=lambda t:time.sleep(min(t,.12)))
end=time.time()+60
assert m.session(1,'A100',3.5,end)==('refused',0)
outcome,cu=m.session(1,'G4',3.5,end)
assert outcome=='done' and state['worker'].wait(timeout=5)==0
assert state['probe_failed'] and state['download_failed']
assert state['calls'].count('new')==2 and state['calls'].count('stop')==1
for case in m.C:
 r=fixture/f'batch{group}_attempt_01_G4'; ack=r/f'{case}.host_ack'; assert ack.is_file()
 print(group,case,'verified fixture SHA/ACK',ack.read_text().strip())
assert m.session(1,'G4',3.5,end)==(outcome,cu) and state['calls'].count('new')==2
print(' PASS: unchanged tar, production launcher/worker with stub solver; refused A100 -> G4, transient probe/download retry, release, resume-safe terminal replay', fixture)
