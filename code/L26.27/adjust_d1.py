from pathlib import Path
import hashlib, shutil
base=Path('/groups/kareem/[用户]/L26_27_CUDSS_20261127')
run=base/'d1'
p=run/'model_p_d1.py';s=p.read_text()
s=s.replace("os.environ['QTL_EXPORT_STEP']=str(i+1 if i+1 in (1,2,50,150,200) else -999)","os.environ['QTL_EXPORT_STEP']=str(i+1 if os.getenv('QTL_CAPTURE')=='1' and i+1 in (1,2,50,150,200) else -999)")
assert s.count("os.getenv('QTL_CAPTURE')=='1'")==1
p.write_text(s)
for name in ('Model1','Model1_sparse'):
 p=run/name/'dynamiccpu_d0.tcl';s=p.read_text()
 old='if {$is in {1 2 3 25 50}} {set ::env(QTL_EXPORT_STEP) $is} else {set ::env(QTL_EXPORT_STEP) -999}'
 new='if {$::env(QTL_CAPTURE) == 1 && $is in {1 2 3 25 50}} {set ::env(QTL_EXPORT_STEP) $is} else {set ::env(QTL_EXPORT_STEP) -999}'
 assert s.count(old)==1;s=s.replace(old,new);p.write_text(s)
# Job script is passed as stdin to a distinct operation and copied byte-for-byte.
files=[run/'model_p_d1.py',run/'Model1/dynamiccpu_d0.tcl',run/'Model1_sparse/dynamiccpu_d0.tcl']
for f in files:print(hashlib.sha256(f.read_bytes()).hexdigest(),f)
