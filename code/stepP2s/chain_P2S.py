# L26.12 P2 接力（Lead 12-07）：staging -> p2s.py（全部阶段，可续跑）
import subprocess,time
from pathlib import Path
O=Path('/content/l2612-P2S');O.mkdir(exist_ok=True);L=open(O/'chain.log','a')
def say(m):L.write(time.strftime('%H:%M:%S ')+m+'\n');L.flush()
i=None
r=subprocess.run(['python','/content/l2612-P2S/stage_P2S.py'],stdout=open(O/'stage.out','a'),stderr=subprocess.STDOUT);say(f'stage rc={r.returncode}')
if r.returncode==0:
    i=subprocess.run(['python','/content/l2612-P2S/p2s.py'],stdout=open(O/'p2s.log','a'),stderr=subprocess.STDOUT);say(f'p2 rc={i.returncode}')
(O/('chain.failed' if r.returncode or i is None or i.returncode else 'chain.ok')).write_text('x\n')
(O/'chain.done').write_text('ok\n');say('chain done')
