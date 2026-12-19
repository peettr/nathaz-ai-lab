"""Independently reconstruct the frozen verdict from the recovered CSVs (stdlib only)."""
import argparse
import csv
import json
import math
import statistics
from pathlib import Path
from datetime import datetime, timedelta

START={'2022wp16':'2022091300','2024wp11':'2024082200','2025wp01':'2025061100'}
LEADS=tuple(range(0,169,6))
GATE='26fed32f5ba357d98e4ad66a7463972904040d0784260f5cbd307f343c125f3f'
RMSE=('rmse_slp_hpa','rmse_u10_ms','rmse_v10_ms','rmse_t2m_k')
KEYS=('abs_slp_hpa','abs_wind_ms')


def verify(root):
    assert (root/'run.exitcode').read_text().strip()=='0'
    orig=json.loads((root/'g0b_metrics.json').read_text())
    meta=json.loads((root/'g0b_provenance.json').read_text())
    assert orig['gate_sha256']==meta['gate_sha256']==GATE
    assert meta['providers']==['CPUExecutionProvider']
    assert meta['calls']=={'A':{'6':63,'24':21},'B':{'6':84,'24':0}}
    res={}; signatures={}
    for variant in ('A','B'):
        with (root/f'g0b_{variant}_per_frame.csv').open(newline='') as f:
            rows=list(csv.DictReader(f))
        assert len(rows)==87 and {(r['typhoon'],int(r['lead_h'])) for r in rows}=={(s,h) for s in START for h in LEADS}
        for r in rows:
            assert r['variant']==variant and r['init_utc']==START[r['typhoon']]
            assert r['valid_utc']==(datetime.strptime(r['init_utc'],'%Y%m%d%H')+timedelta(hours=int(r['lead_h']))).strftime('%Y%m%d%H')
            for k,variable,unit in zip(KEYS,('min_slp','max_wind'),('hpa','ms')):
                assert math.isclose(float(r[k]),abs(float(r[f'pangu_{variable}_{unit}'])-float(r[f'author_{variable}_{unit}'])),abs_tol=1e-10)
            assert all(math.isfinite(float(r[k])) and float(r[k])>=0 for k in KEYS+RMSE)
        signatures[variant]={(r['typhoon'],r['lead_h']):(r['author_sha256'],r['author_min_slp_hpa'],r['author_max_wind_ms']) for r in rows}
        v={'n':len(rows)}
        for k in KEYS:
            a=[float(r[k]) for r in rows]; v[k]=dict(median=statistics.median(a),maximum=max(a))
        v['passed']=all(v[k]['median']<=1 for k in KEYS)
        v['rmse_by_lead']=[dict(lead_h=h,n=3,**{k:math.sqrt(statistics.mean(float(r[k])**2 for r in rows if int(r['lead_h'])==h)) for k in RMSE}) for h in LEADS]
        q=orig['results'][variant]; assert v['passed']==q['passed'] and v['n']==q['n']
        for k in KEYS:
            assert all(math.isclose(v[k][m],q[k][m],abs_tol=1e-10) for m in ('median','maximum'))
        assert len(q['rmse_by_lead'])==len(LEADS)
        for a,b in zip(v['rmse_by_lead'],q['rmse_by_lead']):
            assert a['lead_h']==b['lead_h'] and a['n']==b['n'] and all(math.isclose(a[k],b[k],abs_tol=1e-10) for k in RMSE)
        res[variant]=v
    assert signatures['A']==signatures['B']
    passed=[v for v in res if res[v]['passed']]
    selected=(min(passed,key=lambda v:res[v][KEYS[0]]['median']) if passed else None)
    if len(passed)==2 and res['A'][KEYS[0]]['median']==res['B'][KEYS[0]]['median']:
        selected=None
    assert orig['verdict']['passed']==bool(passed) and orig['verdict']['selected']==selected
    return dict(results=res,passed=bool(passed),selected=selected)


if __name__=='__main__':
    ap=argparse.ArgumentParser(); ap.add_argument('evidence',type=Path); args=ap.parse_args()
    print(json.dumps(verify(args.evidence),indent=2,allow_nan=False))
