import os,re,signal,subprocess,sys,time
log, clocks, budget, *cmd = sys.argv[1:]
with open(log,'wb') as output, open(clocks,'w') as marks:
 p=subprocess.Popen(['timeout','-k','15s',budget,*cmd],stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
 for line in p.stdout:
  elapsed=time.monotonic()
  output.write(line)
  match=re.match(rb'(Time = |ExecutionTime = |deltaT = |Courant Number mean: )',line)
  if match: marks.write(f'{elapsed:.9f} '+line.decode('utf-8','replace'))
 sys.exit(p.wait())
