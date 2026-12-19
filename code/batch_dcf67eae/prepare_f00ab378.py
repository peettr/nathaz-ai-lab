from pathlib import Path as P
import csv,hashlib,datetime,subprocess
src=P('live/w9_b034_dcf67eae'); out=P('psd_f00ab378');out.mkdir()
sha=lambda f:hashlib.sha256(f.read_bytes()).hexdigest()
def rows(f):return list(csv.DictReader(open(f)))
plan=[r['cases'] for r in rows('split_f3ae7d19.csv')][2:]
ge={r['geometry_id']:r for r in rows(src/'geometry_manifest.csv')}
assert len(plan)==len(set(plan))==74 and all(ge[c]['split']=='train' for c in plan) and not set(plan)&{'F083','F122','F145'}
wall=[r for r in rows('wall_fixed8.csv') if int(r['root'][4:7])>=36];assert [c for r in wall for c in r['cases'].split(',')][2:]==plan
with open('merge_candidate_f00ab378.csv','x') as f:
 w=csv.writer(f);w.writerow(['root','pending_before_gate','max_seconds','max_bytes'])
 for r in wall:w.writerow([r['root'],','.join(c for c in r['cases'].split(',') if c in plan),r['seconds'],r['cap_B']])
print(len(wall),sum(int(r['seconds']) for r in wall)/3600,sum(int(r['cap_B']) for r in wall),sum(7*int(ge[c]['floor_count']) for c in plan))
(out/'cases.txt').write_text('\n'.join(plan)+'\n')
files=sorted([*src.glob('*.py'),*src.glob('*.csv'),src/'wind.sha256'])
(out/'source.sha256').write_text(''.join(f'{sha(p)}  {p.name}\n' for p in files))
s=(src/'production_wave.py').read_text()
block=s[s.index('        z=np.asarray([graph',s.index('def pilot():')):s.index("        if not ok: raise ValueError('Kaimal")]
worker="""from production_wave import ROOT,load_wind,force_data,build,DT,wind_sample,ensemble_ratio,emit
from instantiate_geometry_v2 import frame
import csv,numpy as np
from pathlib import Path
plan=Path(__file__).with_name('cases.txt').read_text().splitlines()
def run():
    read=lambda f:list(csv.DictReader(open(ROOT/f,newline='')))
    geom={r['geometry_id']:r for r in read('geometry_manifest.csv') if r['family']=='frame'}
    assert len(geom)==240 and len(plan)==len(set(plan))==74
""" +s[s.index('    entries=read('):s.index('    wind=load_wind();')]+"""    wind=load_wind(); failed=['F083']
    for case in plan:
        row=geom[case];assert row['split']=='train' and case not in failed
        g=frame(row);graph=build(g,1.)
        nodes=[min(graph['floors'][i],key=lambda item:item[1]['x_m'])[0] for i in sorted(graph['floors'])]
        assert len(nodes)==int(row['floor_count'])
        raw=force_data('wind',wind,g,graph,nodes,None)
""" +block+"""        if not ok:
            failed.append(case)
            if len(failed)>3:
                emit(stage='stop',excluded=failed);raise SystemExit(23)
    emit(stage='done',count=len(plan),excluded=failed)
if __name__=='__main__':run()
"""
compile(worker,'gate.py','exec');(out/'gate.py').write_text(worker)
sh=(src/'submit_wave.sh').read_text(); root='/groups/kareem/[用户]/L26_33_20261208/'
job=sh[:sh.index('cd /groups')].replace('L2633B034','L2633PSD').replace('02:48:22','01:00:00')+f"""cd {root}{out}
run=$PWD
free() {{ test "$(df -B1 --output=avail /groups/kareem | tail -1)" -ge 450000000000; }}
trap 'rc=$?; free && printf "%s\n" "$rc" > "$run/run.exitcode"; exit "$rc"' EXIT
free
sha256sum -c inputs.sha256
export PILOT_ROOT={root}{src.name} PILOT_WRITE_CAP=300000000 SENS_ROOT={root}{src.name}
cd "$PILOT_ROOT"
sha256sum -c "$run/source.sha256"
sha256sum -c wind.sha256
"""+sh[sh.index('. /software'):sh.index('for f in wind_seeds')]+"""cd "$work"
set +e
timeout 3300 python3 -Bu "$run/gate.py" > run.stdout 2> run.stderr
rc=$?
set -e
free
test "$(du -sb "$run" run.stdout run.stderr | cut -f1 | paste -sd+ | bc)" -lt 9900000
cp -n run.stdout run.stderr "$run/"
exit "$rc"
"""
job=job.replace('du -sb "$run" run.stdout run.stderr | cut -f1 | paste -sd+ | bc','du -sbc "$run" run.stdout run.stderr | tail -1 | cut -f1')
(out/'job.sh').write_text(job);subprocess.run(['bash','-n',out/'job.sh'],check=True)
(out/'EXPERIMENT_CARD.md').write_text(f'① 独立谱门与生产一致。② 只运行风谱，截面不影响楼层坐标，不做时程。③ {out.resolve()} source.sha256 {sha(out/"source.sha256")} cases.txt {sha(out/"cases.txt")} gate.py {sha(out/"gate.py")}。④ 待登记 {root}{out}/run.stdout。⑤ {datetime.datetime.now().isoformat()} 9种子7频带逐层含端点，任一越界整框剔除，含F083超过3即停；生产逐值复核。\n')
(out/'inputs.sha256').write_text(''.join(f'{sha(p)}  {p.name}\n' for p in sorted(out.iterdir())))
