from pathlib import Path
import csv
from collections import Counter
from datetime import datetime
import hashlib
import io
import json
import math
import re
import tarfile
from zipfile import ZipFile
from zoneinfo import ZoneInfo

r = Path(__file__).resolve().parent
a = r / 'attempt_812746_0'
payload = r / 'payload_3H.tar.gz'
archive = a / 'BG_3H_result.812746.0.zip'
sha = lambda s: hashlib.sha256(s).hexdigest()
assert sha(payload.read_bytes()) == 'c071df385b0e25af9709a663c85073db7c03e75e5827cd4a49ea6c697802428d'
assert sha(archive.read_bytes()) == archive.with_suffix('.zip.sha256').read_text().split()[0] == '707f20599c2757d0b53867e8fb61baa81ba66d821a040f292b6f917f095d3adb'
assert (a/'run.812746.0.exitcode').read_text().strip() == '0'
assert 'Normal termination (return value 0)' in (a/'job.812746.0.log').read_text()
with tarfile.open(payload) as t, tarfile.open(fileobj=io.BytesIO(t.extractfile('payload/BG_3H.tar.gz').read())) as d:
    pts = json.load(d.extractfile('BG_3H/points.json'))
    assert sha(d.extractfile('BG_3H/conf.luwpf').read()) == '597a9ce4dec53632adfbeba36f38513d024837f5a8776feae654ff3653ba2c59'

def check_zip(z, manifest, extra=()):
    assert z.testzip() is None
    names = z.namelist()
    m = json.loads(z.read(manifest))
    assert len(set(names)) == len(names) and set(names) == set(m) | {manifest, *extra}
    for name, checksum in m.items():
        with z.open(name) as f:
            assert hashlib.file_digest(f,'sha256').hexdigest() == checksum, name
    return m

baseline = Path(pts['baseline_path'])
with baseline.open('rb') as f:
    assert hashlib.file_digest(f,'sha256').hexdigest() == '1a3abf2391881e3a0375b8c1774806acea4420a82189be9f92488e0b585910d3'
with ZipFile(baseline) as b:
    check_zip(b,'sha256.json')
    old = json.loads(b.read('pointvalues.json'))

with ZipFile(archive) as z:
    hashes = check_zip(z,'sha256_members.json',('case_status.json',))
    j = lambda n: json.loads(z.read(n+'.json'))
    status, ext = j('case_status'), j('extraction')
    gate, reg = j('production_geometry_gate'), j('production_registration')
    assert gate == j('preflight_production_geometry_gate') and gate['pass_all'] is True
    assert all(gate[k] == 0 for k in ('interior_failed_layers','height_wrong_columns','above_roof','below_roof','exterior_or_perimeter_errors'))
    assert reg == j('preflight_production_registration') and reg['status'] == 'PASS'
    assert reg['native_sha256'] == gate['native_sha256'] == hashes['production_flags.u8']
    assert reg['maxima_xy_m'] == [[2,2]] and reg['selected_offset_xy_m'] == ext['offset'] == old['selected_offset_xy_m'] == [2,2]
    assert status['ok'] is True and status['fixture_only'] is False and status['solver_rc'] == 0
    assert status['terminal_step'] == 43461 and status['avg_samples'] == ['554']
    assert status['vtk_sha256'] == ext['vtk_sha256'] and re.fullmatch('[0-9a-f]{64}',ext['vtk_sha256'])
    assert hashes['BG_3H_pointvalues.csv'] == ext['csv_sha256'] and hashes['BG_3H_point_delta.csv'] == ext['delta_sha256']
    assert not any(n.endswith('.vtk') for n in z.namelist())
    log = z.read('solver.log').decode()
    assert log.index('BG_3H PASS (2.0, 2.0) unique IoU maximum') < log.index('43461 100%')
    assert re.findall(r'Avg samples\s*\|\s*(\d+)',log) == ['554'] and '20000_avg-000043461.vtk saved' in log
    rows = lambda n: list(csv.DictReader(io.StringIO(z.read(n+'.csv').decode())))
    vrows, drows = rows('BG_3H_pointvalues'), rows('BG_3H_point_delta')

def index(rows, id_key='point_id'):
    m = {(row['kind'],str(row[id_key])):row for row in rows}
    assert len(m) == len(rows) == 200
    return m

v, d, frozen, b = index(vrows), index(drows), index(pts['rows']), index(old['rows'],'id')
assert v.keys() == d.keys() == frozen.keys() == b.keys()
assert ext['points'] == status['points'] == len(v) and ext['clamped'] == ext['mixed_solid'] == 0
physical = ['x_m','y_m','z_agl_m']
components = ('u','v','w')
diffs = {q:[] for q in (*components,'vector_speed')}
scalar = []
close = lambda x,y: math.isclose(x,y,rel_tol=1e-12,abs_tol=1e-12)
for k, row in v.items():
    D, F, B = d[k], frozen[k], b[k]
    vec = lambda obj, keys: [float(obj[q]) for q in keys]
    assert vec(row,physical) == vec(D,physical) == vec(F,physical) == B['c38_xyz_m']
    assert vec(row,['sample_x_m','sample_y_m','sample_z_m']) == B['luw_sample_xyz_m']
    assert float(row['actual_agl_m']) == B['actual_agl_m']
    assert row['clamped'] == row['mixed_solid'] == 'False' and float(row['solid_weight']) == 0
    new = vec(row,[q+'_mean_mps' for q in components]); prev = vec(B,[q+'_mps' for q in components]); sc = float(row['scalar_speed_mean_mps'])
    assert all(map(math.isfinite,[*new,*prev,sc]))
    assert sc == float(D['new_scalar_speed_mean_mps']) and D['old_scalar_speed_mean_mps'] == D['delta_scalar_speed_mean_mps'] == ''
    scalar.append(sc)
    for q, x, y in zip(diffs,[*new,math.hypot(*new)],[*prev,math.hypot(*prev)]):
        assert close(x,float(D['new_'+q+'_mps'])) and close(y,float(D['old_'+q+'_mps'])) and close(y,F['old_'+q])
        dx = float(D['delta_'+q+'_mps']); assert close(x-y,dx)
        diffs[q].append((dx,k))

out = {'job':'812746.0','received_member_hashes_verified':len(hashes),'point_groups':dict(Counter(k[0] for k in v)), 'point_scalar_mps_range':[min(scalar),max(scalar)],'registration_iou':reg['aggregate_iou'],'deltas_mps':{}}
for q, ds in diffs.items():
    vals = [x for x,_ in ds]
    out['deltas_mps'][q] = dict(mean_signed=math.fsum(vals)/len(vals),mean_abs=math.fsum(map(abs,vals))/len(vals),signed_min=min(vals),signed_max=max(vals),worst_signed=max(ds,key=lambda t:abs(t[0])))
out.update(status=status, finish_et=datetime.fromtimestamp(1796107065,ZoneInfo('America/New_York')).isoformat(), production_slot_s=677, campaign_gpu_s=29+677, campaign_allocated_core_s=61+2*677, permit_du_bytes=2199552)
print(json.dumps(out,indent=2,allow_nan=False))
