# L26.12 H3 补跑接力（Lead 11-30）：staging -> intervene_H（只补第 41、42 场）；B 对照已在 H′ 做完，不重跑
import subprocess,time
from pathlib import Path
O=Path('/content/l2612-stepH');O.mkdir(exist_ok=True);L=open(O/'chain.log','a')
def say(m):L.write(time.strftime('%H:%M:%S ')+m+'\n');L.flush()
i=None
r=subprocess.run(['python','/content/l2612-stepH/stage_H.py'],stdout=open(O/'stage.out','a'),stderr=subprocess.STDOUT);say(f'stage rc={r.returncode}')
if r.returncode==0:
    i=subprocess.run(['python','/content/l2612-stepH/intervene_H.py'],stdout=open(O/'intervene.log','a'),stderr=subprocess.STDOUT);say(f'intervene rc={i.returncode}')
(O/('chain.failed' if r.returncode or i is None or i.returncode else 'intervene.ok')).write_text('x\n')
(O/'chain.done').write_text('ok\n');say('chain done')
