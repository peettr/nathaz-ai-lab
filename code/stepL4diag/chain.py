import subprocess
from pathlib import Path
O=Path('/content/l2612-diag');O.mkdir(exist_ok=True)
r=subprocess.run(['python','/content/l2612-diag/stage.py'],stdout=open(O/'stage.out','a'),stderr=subprocess.STDOUT)
if r.returncode==0:
    d=subprocess.run(['python','/content/l2612-diag/diag.py','all'],stdout=open(O/'diag.log','a'),stderr=subprocess.STDOUT)
    (O/('chain.done' if d.returncode==0 and (O/'diag.done').exists() else 'chain.failed')).write_text('x\n')
else:(O/'chain.failed').write_text('stage\n')
if not (O/'chain.done').exists():(O/'chain.done').write_text('failed\n')
