#!/usr/bin/env python3
"""Run on CRC to stage a fresh fifth-grid-only L-b0 case. No solver/submission."""
import hashlib
import shutil
import subprocess
from pathlib import Path

base = Path('/groups/kareem/[用户]/L22_6/L22_6_T11_private/layered')
src = base / 'lb0_active_20261201_01'
dst = base / 'lb0_active_n256_20261201_01'

def change(s, old, new):
    if s.count(old) != 1:
        raise ValueError(f'non-unique patch anchor: {old!r}')
    return s.replace(old, new)

subprocess.run(['sha256sum', '-c', 'SHA256SUMS'], cwd=src, check=True)
metrics = src / 'lb0_metrics.json'
assert hashlib.sha256(metrics.read_bytes()).hexdigest() == '94d7089edf5928e77d35a5a1decd41dc842719b6d6b21b34f993208a5ebcf096'
files = [(line.split(maxsplit=1)[1]) for line in (src/'SHA256SUMS').read_text().splitlines()]
dst.mkdir(mode=0o700)
for name in files + ['lb0_metrics.json']:
    target = dst/name
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src/name,target)
for name in ('check_lb_gate.py', 'score_lb0.py', 'build_lb0_cases.py', 'run_lb0.sh'):
    p = dst/name
    txt = p.read_text()
    if name == 'check_lb_gate.py':
        txt = change(txt,'[16, 32, 64, 128]', '[16, 32, 64, 128, 256]')
        txt = change(txt,'exactly four', 'exactly five')
        txt = change(txt,'(16,32,64,128)', '(16,32,64,128,256)')
    elif name == 'score_lb0.py':
        txt = change(txt,'rows=[]', "rows=[] if smoke else json.loads(Path('lb0_metrics.json').read_text())['grids']")
        txt = change(txt,'(16,32,64,128)', '(256,)')
    elif name == 'build_lb0_cases.py':
        txt = change(txt,'(16,32,64,128)', '(256,)')
    else:
        txt = txt.replace(str(src),str(dst))
        txt = change(txt,'L22_T11_active_Lb0','L22_T11_Lb0_n256')
        txt = change(txt,'m_mem_free=4G','m_mem_free=8G')
        start=txt.index('python3 build_lb0_cases.py smoke')
        end=txt.index('python3 build_lb0_cases.py cases',start)
        txt=txt[:start]+txt[end:]
        txt = change(txt,'16 32 64 128','256')
        txt = change(txt,'> lb0_metrics.json','> lb0_metrics_five_grids.json')
    p.write_text(txt)
files.append('lb0_metrics.json')
(dst/'SHA256SUMS').write_text(''.join(f'{hashlib.sha256((dst/p).read_bytes()).hexdigest()}  {p}\n' for p in files))
subprocess.run(['bash','-n','run_lb0.sh'],cwd=dst,check=True)
subprocess.run(['sha256sum','-c','SHA256SUMS'],cwd=dst,check=True)
for name in files:
    if name.endswith('.py'):
        compile((dst/name).read_bytes(),name,'exec')
print(f'Staged {dst}')
