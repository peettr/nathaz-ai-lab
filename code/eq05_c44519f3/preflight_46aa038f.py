from production_wave import binary_check,validate_summary,ROOT,inventory
import csv,os
from pathlib import Path
with open('geometry_manifest.csv') as f:
    rows=[r for r in csv.DictReader(f) if r['family']=='frame']
assert len(rows)==240 and {r['geometry_id'] for r in rows}>={'F066', 'F062', 'F064', 'F065', 'F067', 'F063'}
with open('wind_seeds.csv') as f: seeds=list(csv.DictReader(f))
assert len(seeds)==2160 and len({int(r['seed']) for r in seeds})==2160
assert len({(r['geometry_id'],int(r['wind_index'])) for r in seeds})==2160
for name in ('floor_loads.csv','geometry_manifest.csv','wind_seeds.csv','1886109_source_run.stdout','1886640_run.stdout'):
    assert Path(name).is_symlink() and os.access(name,os.R_OK),name
    with open(name) as f: assert f.readline(),name
v=dict(count=3,zero=1,p50=.004,p95=.02,max=.03,above_1pct=1)
x=dict(external=v.copy(),inertial=v.copy(),samples=4)
validate_summary(x)
assert x['external']['fraction_above_1pct']==1/3
from write_gate import limits,WriteStop
limits(int(os.environ['PILOT_WRITE_CAP'])-4096-11,251,455_000_000_000+4096+11,11)
for args,reason in [((int(os.environ['PILOT_WRITE_CAP'])-4096-10,251,500_000_000_000,11),'byte cap'),
                    ((0,252,500_000_000_000,11),'item cap'),
                    ((0,0,455_000_000_000+4096+10,11),'space floor')]:
    try: limits(*args)
    except WriteStop as e: assert str(e)==reason
    else: raise AssertionError(reason)
print('all three write gates verified at boundaries')
binary_check(); print('scratch links, batch inventory and summary fixture OK',flush=True)

if os.statvfs(ROOT).f_bavail*os.statvfs(ROOT).f_frsize < 455_000_000_000:
    print('write_stop: job entry group free below 455 GB',flush=True)
    raise SystemExit(14)
