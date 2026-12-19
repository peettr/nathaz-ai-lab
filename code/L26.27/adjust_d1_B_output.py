from pathlib import Path
import hashlib
b=Path('/groups/kareem/[用户]/L26_27_CUDSS_20261127/d1/stage_B'); p=b/'model_p_B.py'
s=p.read_text(); old="str(root/'d1/stage_B/pout')"; assert s.count(old)==2
p.write_text(s.replace(old,"os.environ['QTL_OUT_DIR']"))
job=b/'job_d1_B.sh'; s=job.read_text(); s=s.replace(' mkdir "$QTL_EXPORT_DIR"',' mkdir "$QTL_EXPORT_DIR" "$RUN/pout_$solver"\n export QTL_OUT_DIR="$RUN/pout_$solver"',1)
s=s.replace('  cp pout/E_16s_v3.json "pout/E_16s_$solver.json"\n','')
assert 'QTL_OUT_DIR="$RUN/pout_$solver"' in s
job.write_text(s)
paths=[q for q in sorted(b.rglob('*')) if q.is_file() and q.name not in ('inputs_B.sha256',)]
(b/'inputs_B.sha256').write_text(''.join(hashlib.sha256(q.read_bytes()).hexdigest()+'  '+str(q.relative_to(b))+'\n' for q in paths))
print('script',hashlib.sha256(job.read_bytes()).hexdigest(),'model',hashlib.sha256(p.read_bytes()).hexdigest(),'manifest',hashlib.sha256((b/'inputs_B.sha256').read_bytes()).hexdigest())
