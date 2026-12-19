from pathlib import Path as P
import datetime as dt

def put(f,s):
 with open(f,'x') as o:o.write(s)
s=P('reuse_e2e6fda5.py').read_text().replace('Training-date-only timing and geometry sensitivity','Fixed d forecast').replace("'2025-11-05T12'",'sys.argv[2]').replace("out=Path(sys.argv[1]+'_'+name)","out=Path(sys.argv[3])/name").replace("'hrrr_cache'","sys.argv[3]+'/cache'").replace("root=Path('station_pilot_receipt')",'root=Path(sys.argv[3])')
put('unit_d2134.py',s)
put('series_d2134.py','''from pathlib import Path as P
import time,datetime as dt,subprocess as sp,sys,json,tempfile,hashlib,os
r=P('station_pilot_receipt'); result=r/'det.json'; data={}; names={a['station'] for a in json.loads(P('station_coverage_900b3cc1.json').read_text())['stations']}; assert len(names)==12
start=time.monotonic(); missing=[]
for i in range(138):
 init=(dt.date(2025,12,30)+dt.timedelta(days=2*i)).isoformat()+'T12'; t=time.monotonic()
 for trial in range(2):
  try:
   with tempfile.TemporaryDirectory(dir='.') as tmp:
    with open('one.log','wb') as o:sp.run([sys.executable,'-u','unit_d2134.py','shared',init,tmp],stdout=o,stderr=sp.STDOUT,check=True,timeout=850)
    v=json.loads((P(tmp)/'shared.json').read_text());assert len(v)==12 and {s['station'] for s in v}==names and len({s['pid'] for s in v})==1
    data[init]={s['station']:s['speeds'] for s in v};break
  except Exception as e:
   print('ERROR',init,e,P('one.log').read_text(errors='replace')[-1500:],flush=True)
   if trial:missing.append(init)
   else:time.sleep(8)
 blob=json.dumps(data,sort_keys=True).encode();P('next.json').write_bytes(blob);os.replace('next.json',result)
 elapsed=time.monotonic()-start;print('STEP',i+1,init,len(data),time.monotonic()-t,elapsed,hashlib.sha256(blob).hexdigest(),missing,flush=True)
 assert len(missing)<3 and (i<3 or elapsed*138/(i+1)<15.4*3600), 'budget or missing inputs'
assert len(data)==138,missing
''')
w=P('station_pilot_2134b156.sh').read_text().split('for mode in shared')[0]+'''Vernier/.venv/bin/python -u series_d2134.py
'''
put('worker_d2134.sh',w)
s=P('control_2134b156.sh').read_text().replace('2134b156','2134b156d').replace('#2134b156d','#2134b156').replace('station_pilot_2134b156d.sh','worker_d2134.sh').replace('reuse_e2e6fda5.py','unit_d2134.py series_d2134.py').replace('训练期核验','隔日推理').replace('30m','930m').replace('--every 90 --max-hours 0.62','--every 150 --max-hours 15.65 --pull-every 4 --pull "$root/station_pilot_receipt/det.json:$base/d2134_progress.json" --max-total-mb 70').replace('--keep 40','--keep 150').replace('deadline=$((alloc_start+48*3600))','deadline=$(date -d "2026-12-12 15:48:00 EST" +%s)')
s=s.replace('allocated=1\n','''allocated=1
unit=vernier-d2134-cut
systemd-run --user --unit="$unit" --on-active="$((alloc_start+57000-$(date +%s)))s" --timer-property=AccuracySec=1s /bin/bash "$base/cut_d2134.sh" "$(command -v colab)" "$cfg" "$session"
systemctl --user is-active "$unit.timer"
systemctl --user show "$unit.timer" -p NextElapseUSecMonotonic
[[ $(systemctl --user show "$unit.service" -p ActiveState --value) == inactive ]]
''').replace('date -Is; "${cl[@]}" sessions || true;', 'date -Is; "${cl[@]}" sessions || true; if [[ $rc == 0 ]]; then systemctl --user stop vernier-d2134-cut.timer; fi;')
put('control_d2134.sh',s)
put('cut_d2134.sh','''cd ./23_AI_Weather/06_Logs/r23_2_vernier_okc
exec >> cutoff_d2134.log 2>&1
date -Is
cl=("$1" --auth oauth2 --config "$2")
timeout 60 "${cl[@]}" download -s "$3" /content/vernier_okc/station_pilot_receipt/det.json "$PWD/cut_d2134.json"
"${cl[@]}" stop -s "$3"
"${cl[@]}" sessions
date -Is
''')
