from pathlib import Path
import datetime as dt, subprocess as sp, time, os, json, sys
base=Path(__file__).resolve().parent
os.chdir(base)
end=dt.datetime.fromisoformat('2026-12-12T00:56:55-05:00').timestamp()
last=dt.datetime.fromisoformat('2026-12-12T00:10:33-05:00').timestamp()
owner='.colab_owner_e2e6fda5'
session='r232-vernier-okc-e2e6fda5-t4'
def check():
    sp.run(['sha256sum','-c','e2e6fda5_pre.sha256'],check=True)
    a=json.loads(sp.check_output(['pplan','check','--agent','r23-2','--project-code','R23','--action','colab','--sub-code','R23.2','--cwd',str(base.parents[1]/'11_Subprojects/R23.2')]))
    assert a['allow'] and a['code']=='R23.2'
    assert not Path('station_pilot_receipt_e2e6fda5').exists() and not Path('state_e2e6fda5.json').exists()
    assert not Path('station_pilot_e2e6fda5_live.log').exists()
    template=Path('control_e2e6fda5.sh').read_text(); assert template.count(owner)==1
    return template
if sys.argv[1:]==['--check']:
    check(); print(dt.datetime.fromtimestamp(end),dt.datetime.fromtimestamp(last+330));sys.exit(0)
assert 'Allocation refused' in Path('./platform/longjobs/1212-001031-df53.log').read_text()
for i in range(3,12):
    if max(time.time(),last+330)>=end-15:break
    print('next earliest EST',dt.datetime.fromtimestamp(last+330),flush=True)
    time.sleep(max(0,last+330-time.time()))
    template=check()
    if not 300<=time.time()-last<590 or time.time()>=end-15:break
    assert set(Path('.').glob(owner+'*'))=={Path(owner)}|{Path(owner+f'_{j:02}') for j in range(2,i)}
    path=Path(f'control_e2e6fda5_{i:02}.sh')
    with path.open('x') as f:f.write(template.replace(owner,owner+f'_{i:02}'))
    with Path(f'allocation_e2e6fda5_{i:02}.txt').open('x') as log:
        proc=sp.Popen(['bash',str(path)],stdout=sp.PIPE,stderr=sp.STDOUT,text=True)
        lines=[]
        for line in proc.stdout:
            print(line,end='',flush=True);log.write(line);log.flush();lines.append(line)
        rc=proc.wait();log.write(f'exit={rc}\n')
    if rc!=1 or not lines or 'Allocation refused (precondition failed)' not in lines[-1] or 'Creating session' not in lines[-2] or session not in lines[-2]:sys.exit(rc)
    last=time.time()
sys.exit(75)
