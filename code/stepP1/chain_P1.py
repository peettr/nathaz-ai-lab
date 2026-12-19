# L26.12 P1 接力（Lead 11-30）：staging -> selftest -> 正式
import subprocess,time,json
from pathlib import Path
O=Path('/content/l2612-P1');O.mkdir(exist_ok=True);L=open(O/'chain.log','a')
def say(m):L.write(time.strftime('%H:%M:%S ')+m+'\n');L.flush()
r=subprocess.run(['python','/content/l2612-P1/stage_P1.py'],stdout=open(O/'stage.out','a'),stderr=subprocess.STDOUT);say(f'stage rc={r.returncode}')
if r.returncode==0:
    t=subprocess.run(['python','/content/l2612-P1/intervene_P1.py','--selftest'],stdout=open(O/'selftest.log','a'),stderr=subprocess.STDOUT);say(f'selftest rc={t.returncode}')
    t0=time.time()
    while (O/'hold').exists() and not (O/'abort').exists() and time.time()-t0<5400:time.sleep(20)
    say('hold released' if not (O/'hold').exists() else 'hold timeout/abort')
    if t.returncode==0 and not (O/'hold').exists() and not (O/'abort').exists():
        i=subprocess.run(['python','/content/l2612-P1/intervene_P1.py'],stdout=open(O/'intervene.log','a'),stderr=subprocess.STDOUT);say(f'intervene rc={i.returncode}')
(O/'chain.done').write_text('ok\n');say('chain done')
