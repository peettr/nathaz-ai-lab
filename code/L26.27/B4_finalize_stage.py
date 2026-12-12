from pathlib import Path
import hashlib
r=Path('/groups/kareem/[用户]/L26_27_CUDSS_20261127/d1/stage_B4')
p=r/'job_B4.sh';s=p.read_text()
needle='done\nprintf '
assert s.count(needle)==1
s=s.replace(needle,'done\nif python3 "$RUN/analyze_zero.py" "$RUN" > "$RUN/zero_pivot_summary.log" 2>&1; then echo DIAG=PROCESS_OK >> status.txt; else echo DIAG=UNAVAILABLE >> status.txt; fi\nprintf ')
p.write_text(s)
manifest=r/'inputs_B4.sha256';lines=manifest.read_text().splitlines();out=[]
for line in lines:
 _,rel=line.split('  ',1);file=r/rel;out.append(hashlib.sha256(file.read_bytes()).hexdigest()+'  '+rel)
file=r/'analyze_zero.py';out.append(hashlib.sha256(file.read_bytes()).hexdigest()+'  analyze_zero.py')
manifest.write_text('\n'.join(out)+'\n')
print('manifest_sha256',hashlib.sha256(manifest.read_bytes()).hexdigest(),'count',len(out))
