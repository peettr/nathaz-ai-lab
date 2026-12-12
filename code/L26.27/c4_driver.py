#!/usr/bin/env python3
"""One process per case/thread/repeat; preserve failures separately."""
import hashlib,json,os,pathlib,subprocess,sys,time
root=pathlib.Path(__file__).resolve().parent
manifest=json.loads((root/'regularized/manifest.json').read_text())
with (root/'rows_C4.jsonl').open('w',buffering=1) as out:
 for case in manifest:
  path=root/'regularized'/case['case']
  for filename,digest in case['files_sha256'].items():
   assert hashlib.file_digest((path/filename).open('rb'),'sha256').hexdigest()==digest,(path,filename)
  for threads in (8,48):
   for rep in range(1,6):
    argv=[str(root/'c4_pardiso'),str(path),str(case['n']),str(case['nnz']),str(case['mtype']),str(threads)]
    t=time.monotonic()
    try:
     p=subprocess.run(argv,capture_output=True,text=True,timeout=180,env={**os.environ,'OMP_NUM_THREADS':str(threads),'MKL_NUM_THREADS':str(threads)})
     row={'case':case['case'],'threads':threads,'repeat':rep,'exit_code':p.returncode,'wall_s':time.monotonic()-t,'stderr_tail':p.stderr[-1000:]}
     try: row.update(json.loads(p.stdout.strip()))
     except (ValueError,TypeError): row['stdout_tail']=p.stdout[-1000:]
    except subprocess.TimeoutExpired as e: row={'case':case['case'],'threads':threads,'repeat':rep,'error':'timeout','wall_s':time.monotonic()-t}
    out.write(json.dumps(row)+'\n');out.flush();print(json.dumps(row),flush=True)
print('C4_RUN_COMPLETE',flush=True)
