"""F125 paired sampling diagnostic. Run on allocated CRC node, not 工作站."""
import argparse
import csv
import hashlib
import json
import os
from pathlib import Path


def compare(response, drift, dt):
    import numpy as np
    from scipy.signal import firwin, resample_poly, upfirdn
    x = np.asarray(response[:, drift], dtype=np.float64)
    if not np.isfinite(x).all():
        raise ValueError('nonfinite response')
    ref = np.max(np.abs(x), axis=0)
    rows = []
    for rate in (20, 50, 100):
        d = round(1/(dt*rate))
        if not np.isclose(d*dt*rate, 1, rtol=0, atol=1e-12):
            raise ValueError('rate is not an integer decimation')
        # Same zero-phase FIR and linear padding as scipy resample_poly(1,d).
        delay = 10*d
        h = firwin(2*delay+1, 1/d, window=('kaiser', 5.0))
        filtered = upfirdn(h, x, axis=0, mode='line')[delay:delay+len(x)]
        both64 = resample_poly(x, 1, d, axis=0, padtype='line')
        np.testing.assert_allclose(filtered[::d], both64, rtol=1e-12, atol=1e-14)
        for mode, y in [('filter_only',filtered),('pick_only',x[::d]),('filter_and_pick',both64.astype('<f4'))]:
            got = np.max(np.abs(y), axis=0)
            for i, (a,b) in enumerate(zip(ref,got),1):
                err = float(abs(b-a)/a) if a else (0.0 if b==0 else None)
                rows.append(dict(rate_hz=rate,method=mode,floor=i,peak_native=float(a),peak_variant=float(b),relative_error=err,passed=err is not None and err<=.01))
    eligible = [r for r in (20,50,100) if all(v['passed'] for v in rows if v['rate_hz']==r and v['method']=='filter_and_pick')]
    return rows, min(eligible, default=None)


def main(parent, out):
    import numpy as np
    import pilot
    from b0_pair_cal_v3 import setup, DT, force_data
    from earthquake_pilot import earthquake
    from pilot_io import peak
    records = [json.loads(line) for line in (parent/'run.stdout').read_text().splitlines() if line.startswith('{')]
    old = next(r for r in records if r.get('stage')=='calibrated' and r.get('case')=='F125')
    old_wind = next(r for r in records if r.get('stage')=='checks' and r.get('case')=='F125' and r.get('kind')=='WIND' and r.get('index')==0)
    row = next(r for r in csv.DictReader(open('geometry_manifest.csv',newline='')) if r['geometry_id']=='F125')
    g, graph, _, nodes, a, b, periods, scale = setup(row)
    # simulate() rebuilds the OpenSees domain; consume the eigenvectors first.
    print('stage: read damper modes from setup domain', flush=True)
    dspec = pilot.damper_spec(graph,2*np.pi/periods[0],int(row['seed']))
    eq, meta = earthquake(263301)
    print('stage: elastic earthquake reconstruction', flush=True)
    elastic, *_ = pilot.simulate(graph,nodes,a,b,eq,'EQ')
    caps = pilot.transfer_caps(g,graph,elastic,old['factor'])
    for k in ('i','j','level','c','alpha'):
        if not np.isclose(dspec[k],old['damper'][k],atol=1e-12,rtol=1e-10):
            raise ValueError(f'pilot damper mismatch: {k}')
    np.testing.assert_allclose(scale,old['scale'],rtol=1e-10,atol=1e-12)
    wind = force_data('wind',pilot.load_wind(),g,graph,nodes,np.asarray(eq))
    result = {'case':'F125','provenance':'same-code/inputs reconstruction; no old full-step response retained','source_job':1886800,'source_log_sha256':hashlib.sha256((parent/'run.stdout').read_bytes()).hexdigest(),'selection_gate':0.01,'results':{}}
    for kind,vals,source in [('WIND',wind,'measured_0deg_scaled'),('EQ',eq,'synthetic_code_spectrum_263301_x1.0')]:
        print(f'stage: full-step {kind} reconstruction', flush=True)
        _,x,online,seconds = pilot.simulate(graph,nodes,a,b,vals,kind,caps,dspec,keep=True)
        if not np.array_equal(online,peak(x)):
            raise ValueError('native peak mismatch')
        rows,rate = compare(x,slice(len(nodes),2*len(nodes)),DT)
        if kind=='WIND':
            ratios=[r['relative_error'] for r in rows if r['rate_hz']==20 and r['method']=='filter_and_pick']
            np.testing.assert_allclose(ratios,old_wind['by_floor'],rtol=1e-6,atol=1e-8)
        rowout=dict(source=source,samples=len(x),duration_s=(len(x)-1)*DT,seconds=seconds,selected_hz=rate,rows=rows)
        with (out/f'{kind}_rate_diag.json').open('x') as f:
            json.dump(rowout,f,indent=2,allow_nan=False)
        result['results'][kind]=rowout
        print(json.dumps(dict(kind=kind,selected_hz=rate,seconds=seconds)),flush=True)
    with (out/'rate_diag.json').open('x') as f:
        json.dump(result,f,indent=2,allow_nan=False)
    with (out/'rate_diag.csv').open('x',newline='') as f:
        fields=['kind','rate_hz','method','floor','peak_native','peak_variant','relative_error','passed']
        w=csv.DictWriter(f,fieldnames=fields); w.writeheader()
        for kind,entry in result['results'].items():
            w.writerows(dict(kind=kind,**r) for r in entry['rows'])
    return 0 if all(v['selected_hz'] is not None for v in result['results'].values()) else 2


if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('parent',type=Path); p.add_argument('out',type=Path); a=p.parse_args()
    os.environ['PILOT_ROOT']=str(a.out)
    raise SystemExit(main(a.parent,a.out))
