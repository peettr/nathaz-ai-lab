from pathlib import Path
import hashlib
base=Path('/groups/kareem/[用户]/L26_27_CUDSS_20261127')
run=base/'d1'
files=[run/'job.sh',run/'model_p_d1.py',base/'d0b/build/OpenSees',base/'inputs/freeze_final.json',base/'inputs/T114_6_pressure_0.mat',base/'patch/convert_raw.py']
files.extend(sorted((run/'Model1').iterdir()))
files.extend(sorted((run/'Model1_sparse').iterdir()))
files=[f for f in files if f.is_file()]
manifest=run/'inputs.sha256'
with manifest.open('w') as out:
 for f in files:
  h=hashlib.sha256()
  with f.open('rb') as stream:
   for chunk in iter(lambda:stream.read(1024*1024),b''):h.update(chunk)
  out.write(f'{h.hexdigest()}  {f.relative_to(base)}\n')
print('FROZEN_FILES',len(files),'MANIFEST_SHA256',hashlib.sha256(manifest.read_bytes()).hexdigest())
for f in (run/'job.sh',run/'model_p_d1.py',run/'Model1/dynamiccpu_d0.tcl',run/'Model1_sparse/dynamiccpu_d0.tcl'):
 print(hashlib.sha256(f.read_bytes()).hexdigest(),f)
