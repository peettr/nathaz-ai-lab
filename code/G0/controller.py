"""Owned disposable Colab lifecycle; only pull small verified evidence."""
import json, os, re, subprocess, tarfile, time
from pathlib import Path
from datetime import datetime
from zoneinfo import ZoneInfo
D=Path(__file__).resolve().parent
ATTEMPT=os.environ.get('G0_ATTEMPT','9f3500b3')
assert re.fullmatch(r'9f3500b3(?:-r[1-9][0-9]*)?',ATTEMPT)
S='l2628-v2-g0-'+ATTEMPT
STATE=Path.home()/'.hermes/profiles/researchos-qtl-quick/cache/scratch'/f'colab_state_{ATTEMPT}.json'
C=['colab','--auth','oauth2','--config',str(STATE)]
R='/content/g0'

def invoke(args, timeout=75, check=True, stdin=None):
    p=subprocess.run(args,input=stdin,text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=timeout)
    print(p.stdout,flush=True)
    if check and p.returncode: raise RuntimeError(f'{args[:2]} exit {p.returncode}')
    return p

def stamp(): return datetime.now(ZoneInfo('America/New_York')).isoformat()

def usage():
    s=invoke(C+['usage'],check=False).stdout
    b=re.search(r'Current balance: ([\d,.]+)',s); r=re.search(r'Usage rate: ([\d,.]+)',s)
    return [float(m[1].replace(',','')) if m else None for m in (b,r)]

def main():
    active=invoke(['colab','--auth','oauth2','sessions']).stdout
    assert S not in active and not STATE.exists()
    with (D/f'.colab_owner_{ATTEMPT}').open('x') as f: f.write(f'#9f3500b3 quick {S} {stamp()}\n')
    gpu=os.environ.get('G0_GPU','T4')
    assert gpu in ('T4','A100','L4','CPU')
    cpu=gpu=='CPU'
    ev={'name':S,'gpu_requested':gpu,'before':usage(),'start':stamp()}; t=time.monotonic(); allocated=False; watcher=False
    out=D/f'evidence_{ATTEMPT}'; out.mkdir(exist_ok=False)
    try:
        p=invoke(C+['new','-s',S]+(['--high-mem'] if cpu else ['--gpu',gpu]),timeout=100,check=False)
        if p.returncode:
            ev['allocation_error']=next((line.strip() for line in reversed(p.stdout.splitlines()) if 'Service Unavailable' in line or 'refused' in line.lower()), f'new exit {p.returncode}')
            raise RuntimeError(f'Colab {gpu} allocation failed')
        allocated=True
        ev['allocated']=usage(); ev['allocated_at']=stamp(); balance,rate=ev['before'][0],ev['allocated'][1]
        assert balance is not None and rate is not None and rate>0
        # Leave at least 180 seconds for the last probe, pull and teardown.
        deadline=t+min(3600, 4.45/rate*3600-180)
        init="from pathlib import Path; p=Path('/content/g0'); p.mkdir(); (p/'.colab_owner').write_text('#9f3500b3 quick'); import subprocess\n"
        init+= "(p/'cpu_mode').touch(); print(Path('/proc/meminfo').read_text().splitlines()[0])\n" if cpu else "subprocess.run(['nvidia-smi','--query-gpu=name,memory.total','--format=csv'],check=True)\n"
        invoke(C+['exec','-s',S],stdin=init)
        for p,n in [(D/'pangu_lq.py','pangu_lq.py'),(D.parents[1]/'D0b/inputs_for_D0c/D0c_inputs.zip','inputs.zip')]:
            if n=='inputs.zip': p=D.parent.parent/'D0b/inputs_for_D0c/D0c_inputs.zip'
            invoke(C+['upload','-s',S,str(p),f'{R}/{n}'],timeout=110)
        invoke(C+['exec','-s',S,'-f',str(D/'launch_vm.py')]);
        hours='1.1'
        invoke(['colab-keepalive','--config',str(STATE),'-s',S,'--log',R+'/worker.log','--until-marker',R+'/done','--every','120','--max-hours',hours,'--expect-hours',hours,'--no-remind','--detach']); watcher=True
        time_of_usage=0
        while time.monotonic()<deadline:
            if time.monotonic()-time_of_usage>100:
                now=usage()[0]; ev['last_balance']=now; time_of_usage=time.monotonic()
                if now is not None and balance-now>=4.55: break
            probe=invoke(C+['exec','-s',S,'--timeout','20'],timeout=47,check=False,stdin="from pathlib import Path; p=Path('/content/g0'); print('TERMINAL_READY' if (p/'done').exists() else 'running'); print('\n'.join((p/'worker.log').read_text(errors='replace').splitlines()[-4:]))\n".replace("print('\n'.join","print('\\n'.join"))
            if 'TERMINAL_READY' in probe.stdout.splitlines():
                ev['done_marker']=True; break
            time.sleep(25)
        if not ev.get('done_marker'):
            ev['budget_stop']=True
            invoke(C+['exec','-s',S,'--timeout','12'],timeout=38,check=False,stdin="import subprocess; subprocess.run('cd /content/g0; tar -czf partial.tar.gz --ignore-failed-read worker.log *.json *.csv', shell=True)\n")
        source='partial.tar.gz' if ev.get('budget_stop') else 'evidence.tar.gz'
        arc=out/source
        invoke(C+['download','-s',S,R+'/'+source,str(arc)],timeout=75)
        with tarfile.open(arc) as z:
            for m in z.getmembers():
                assert m.isfile() and Path(m.name).name==m.name and m.size<5_000_000
                with (out/m.name).open('xb') as f: f.write(z.extractfile(m).read())
    except Exception as e:
        ev['error']=str(e); print(repr(e),flush=True)
    finally:
        if watcher:
            try: invoke(['systemctl','--user','stop',f'colab-keepalive-{S}','--no-block'],check=False,timeout=12)
            except Exception as e: ev['watcher_stop_error']=str(e)
        if allocated or STATE.exists():
            try: invoke(C+['stop','-s',S],timeout=50,check=False)
            finally:
                state=invoke(C+['sessions'],check=False).stdout
                ev['session_absent']=S not in state and 'Traceback' not in state
        ev['end']=stamp(); ev['elapsed_seconds']=time.monotonic()-t; ev['after']=usage()
        if ev.get('allocated',[None,None])[1] is not None:
            rb,ra=ev['before'][1],ev['allocated'][1]
            ev['cu_estimate']=ev['elapsed_seconds']/3600*max(0,ra-(rb or 0))
        (out/'runtime.json').write_text(json.dumps(ev,indent=2)); print(json.dumps(ev),flush=True)

if __name__=='__main__': main()
