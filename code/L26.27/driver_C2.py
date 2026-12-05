#!/usr/bin/env python3
"""Sequential isolated PARDISO workers with explicit bounded budget."""
import argparse,json,os,subprocess,sys,time
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('--root',required=True);p.add_argument('--deadline-seconds',type=int,default=5100);a=p.parse_args()
root=Path(a.root);start=time.monotonic();paths=[*sorted((root/'p_export_1').glob('step_*.npz')),*sorted((root/'coarse_export_1').glob('step_*.npz'))];paths=[x for x in paths if not x.name.startswith('step_-')];assert len(paths)==10,paths
out=Path('pardiso_rows.jsonl');assert not out.exists();out.touch()
for matrix in paths:
 for threads in (1,8,48):
  for repeat in range(1,6):
   if time.monotonic()-start>a.deadline_seconds:
    print('BUDGET_STOP',matrix,threads,repeat,flush=True);sys.exit(0)
   cmd=[sys.executable,'worker_C2.py','--matrix',str(matrix),'--threads',str(threads),'--repeat',str(repeat)]
   env=os.environ.copy();env['OMP_NUM_THREADS']=str(threads);env['MKL_NUM_THREADS']=str(threads)
   try: r=subprocess.run(cmd,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,timeout=max(90,min(300,a.deadline_seconds-int(time.monotonic()-start))))
   except subprocess.TimeoutExpired as e:
    r=None;output=(e.stdout or b'').decode(errors='replace') if isinstance(e.stdout,bytes) else (e.stdout or '')
   else:output=r.stdout
   with out.open('a') as f:
    for line in output.splitlines():
     if line.startswith('RESULT_JSON '):f.write(line.removeprefix('RESULT_JSON ')+'\n')
    if r is None or r.returncode!=0:
     f.write(json.dumps({'status':'error','matrix':str(matrix),'threads':threads,'repeat':repeat,'returncode':None if r is None else r.returncode,'tail':output[-1500:]})+'\n')
   print('WORKER',matrix.name,threads,repeat,'rc',None if r is None else r.returncode,'tail',output[-500:],flush=True)
   if r is None or r.returncode!=0:sys.exit(2)
print('COMPLETE',flush=True)
