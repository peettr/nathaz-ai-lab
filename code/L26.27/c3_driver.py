#!/usr/bin/env python3
"""One native PARDISO process per matrix/config/repeat, append-only JSONL."""
import json,os,pathlib,subprocess,sys,time,hashlib
run=pathlib.Path(__file__).resolve().parent
rows=json.loads((run/'matrices_v2/manifest.json').read_text())
assert len(rows)==10
with (run/'rows_C3.jsonl').open('x',buffering=1) as out:
 for row in rows:
  case=pathlib.Path(row['header']).parent
  assert hashlib.sha256(pathlib.Path(row['header']).read_bytes()).hexdigest()==row['header_sha256']
  for name,sha in row['files_sha256'].items():
   assert hashlib.sha256((case/(name+'.bin')).read_bytes()).hexdigest()==sha,(case,name)
  for threads in (1,8,48):
   for rep in range(5):
    command=[str(run/'c3_pardiso'),str(case),str(row['n']),str(row['nnz']),str(row['mtype']),str(threads)]
    started=time.monotonic()
    cp=subprocess.run(command,text=True,capture_output=True,env={**os.environ,'OMP_NUM_THREADS':str(threads),'MKL_NUM_THREADS':str(threads)},timeout=900)
    record={'id':row['id'],'n':row['n'],'nnz_solver':row['nnz'],'mtype':row['mtype'],'symmetry_ratio':row['symmetry_ratio'],'threads':threads,'repeat':rep,'exitcode':cp.returncode,'elapsed_s':time.monotonic()-started,'stderr':cp.stderr[-1200:]}
    if cp.returncode==0:record.update(json.loads(cp.stdout))
    out.write(json.dumps(record)+'\n'); print(row['id'],threads,rep,cp.returncode,flush=True)
    if cp.returncode!=0:sys.exit(2)
print('C3_COMPLETE_150')
