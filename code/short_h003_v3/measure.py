import os,re,signal,subprocess,sys,threading,time
log, clocks, budget, *cmd = sys.argv[1:]
finished=threading.Event()
storage_stop=threading.Event()

def watch_group(proc):
 while not finished.wait(60):
  try:
   rows=subprocess.check_output(['df','-PB1','/groups/kareem'],timeout=10).splitlines()
   available=int(rows[-1].split()[3])
   if available>=450000000000:
    continue
   reason=f'group available={available} B below 450000000000 B'
  except (subprocess.SubprocessError,OSError,IndexError,ValueError) as exc:
   reason=f'group df unavailable: {exc}'
  storage_stop.set()
  print(reason,file=sys.stderr,flush=True)
  try:
   os.killpg(proc.pid,signal.SIGTERM)
   if not finished.wait(15):
    os.killpg(proc.pid,signal.SIGKILL)
  except ProcessLookupError:
   pass
  return

with open(log,'wb') as output, open(clocks,'w') as marks:
 p=subprocess.Popen(['timeout','-k','15s',budget,*cmd],stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
 watcher=threading.Thread(target=watch_group,args=(p,),daemon=True)
 watcher.start()
 for line in p.stdout:
  elapsed=time.monotonic()
  output.write(line)
  match=re.match(rb'(Time = |ExecutionTime = |deltaT = |Courant Number mean: )',line)
  if match: marks.write(f'{elapsed:.9f} '+line.decode('utf-8','replace'))
 rc=p.wait()
 finished.set()
 watcher.join(timeout=11)
 sys.exit(85 if storage_stop.is_set() else rc)
