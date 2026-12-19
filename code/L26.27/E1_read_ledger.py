from pathlib import Path
import subprocess, csv, sys, os
from datetime import datetime
from zoneinfo import ZoneInfo
root=Path('/groups/kareem/[用户]/L26_27_CUDSS_20261127')
items='d0:1830269:4 d0b:1830560:4 d0c:1830743:4 d0d:1830967:4 d0e_v3:1831595:4 d0f_v2:1834286:4 d0g:1834398:4 d1/stage_A:1834521:1 d1/stage_B:1835833:1 d1/stage_C:1835812:48 d1/stage_B2:1835970:1 d1/stage_C2:1835975:48 d1/stage_C3:1836091:48 d1/stage_B3:1836563:1 d1/stage_B4:1837155:1 d1/stage_C4:1837489:48 d1/stage_B5:1837514:1 d1/stage_B6:1837991:1 d1/stage_D3c:1839015:1 d1/stage_B6c:1839455:1 d1/stage_C5/cpu:1840438:48 d1/stage_C5/gpu:1840416:1'
tz=ZoneInfo('America/New_York')
def fmt(t):
    return datetime.fromtimestamp(t,tz).isoformat()
w=csv.writer(sys.stdout); w.writerow(('stage','job','slots','stdout_birth_est','stdout_mtime_est','exit_marker_mtime_est','stdout_based_core_hours','stdout_plus_exit_core_hours','evidence'))
for item in items.split():
    stage,jid,slots=item.split(':'); p=root/stage; slots=int(slots)
    logs=sorted(p.glob('*.o'+jid)); markers=sorted(p.glob('run*.exitcode'))
    if not logs or not markers:
        w.writerow((stage,jid,slots,'','','','','','missing stdout or terminal marker')); continue
    assert len(logs)==len(markers)==1,(stage,logs,markers)
    a,b,e=map(int,subprocess.check_output(['stat','-c','%W %Y',logs[0]],text=True).split()+[int(markers[0].stat().st_mtime)])
    assert 0<a<=b and a<=e,(stage,a,b,e)
    w.writerow((stage,jid,slots,fmt(a),fmt(b),fmt(e),f'{(b-a)*slots/3600:.6f}',f'{(max(b,e)-a+1)*slots/3600:.6f}',f'{logs[0].name};{markers[0].name}'))
