from pathlib import Path
import hashlib
p=Path('make_table.py'); s=p.read_text(); bad="lambda m:m[1]+'\n'+'\n'.join(f'{x:.17g}' for x in corrected)+'\n'+m[3]"
assert s.count(bad)==1 and not Path('run.exitcode').exists() and not Path('scheduler.log').exists()
s=s.replace(bad,"lambda m:m[1]+chr(10)+chr(10).join(f'{x:.17g}' for x in corrected)+chr(10)+m[3]")
compile(s,str(p),'exec'); p.write_text(s)
f=Path('SHA256SUMS'); rows=f.read_text().splitlines(); assert sum(r.endswith('  make_table.py') for r in rows)==1
f.write_text('\n'.join(hashlib.sha256(p.read_bytes()).hexdigest()+'  make_table.py' if r.endswith('  make_table.py') else r for r in rows)+'\n')
