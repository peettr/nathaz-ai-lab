#!/usr/bin/env python3
"""Publish English Case C handoff ONLY after all A100 evidence is verified."""
import csv,hashlib,io,json,math,pathlib,re,sys,zipfile
ROOT=pathlib.Path(__file__).resolve().parent/'run_20261128_0830_v3'
PROJECT=ROOT.parents[2]
HANDOFF=PROJECT/'04_Handoffs'
CASES=('0D','1D','2D')

def sha(data):return hashlib.sha256(data).hexdigest()

def main():
    attempts=sorted(ROOT.glob('attempt_*'))
    assert attempts,'no controller attempt'
    spool=pathlib.Path.home()/'luw_tmp/caseC_90042c3a_20261128/controller.log'
    events=[json.loads(line) for line in spool.read_text().splitlines()]
    assert any(e['event']=='all_verified' and set(e['cases'])==set(CASES) for e in events)
    stops=[e for e in events if e['event']=='stop_reconciled']
    assert stops and all(e['global_absent'] for e in stops)
    orphan=[e for e in events if e['event']=='orphan_audit']
    assert len(orphan)>=len(stops) and all(e['exit']==0 for e in orphan)
    resources=[e for e in events if e['event']=='allocated']
    upper=sum(e['CU_upper'] for e in stops)
    assert len(stops)==len(resources) and upper<=4,(upper,stops)
    stage=json.loads((ROOT/'payload/STAGING.json').read_text())
    output={};details={}
    for c in CASES:
        matches=[(a/f'{c}_result.zip',a/f'{c}.ack.json') for a in attempts if (a/f'{c}_result.zip').exists() and (a/f'{c}.ack.json').exists()]
        assert len(matches)==1,(c,matches)
        zpath,apath=matches[0];ack=json.loads(apath.read_text())
        assert sha(zpath.read_bytes())==ack['zip_sha256']
        with zipfile.ZipFile(zpath) as z:
            assert z.testzip() is None
            b=z.read(f'caseC_{c}_pointvalues.csv');meta=json.loads(z.read('extraction.json'))
            assert sha(b)==ack['csv_sha256']==meta['csv_sha256']
            assert sha((ROOT/'payload'/f'caseC_{c}_points.csv').read_bytes())==meta['points_sha256']
            assert meta['point_count']==120 and meta['selected_offset_xy_m']==[2,2]
            assert meta['registration']['selected_offset_xy_m']==[2,2]
            rows=list(csv.DictReader(io.StringIO(b.decode())))
            source=list(csv.DictReader((ROOT/'payload'/f'caseC_{c}_points.csv').open()))
            assert len(rows)==len(source)==120 and [r['point_id'] for r in rows]==[r['point_id'] for r in source]
            for rec in rows:
                for key in ('u_mean_mps','v_mean_mps','w_mean_mps','scalar_speed_mean_mps'):
                    assert math.isfinite(float(rec[key]))
            assert sum(r['clamped']=='True' for r in rows)==ack['clamped']==meta['clamped']
            assert sum(r['mixed_solid']=='True' for r in rows)==ack['mixed_solid']==meta['mixed_solid']
            solver=z.read(f'{c}_solver.log').decode(errors='replace')
            m=re.findall(r'Avg samples\s*\|\s*(\d+)',solver)
            assert m and int(m[-1])>0,(c,'no average sample count')
            assert re.search(r'14487\s+100%',solver),(c,'no terminal step')
            assert 'Task finished' in solver
            details[c]={'ack':ack,'meta':meta,'samples':int(m[-1]),'zip_sha256':sha(zpath.read_bytes())}
            output[c]=b
    doc=HANDOFF/'C38.2_caseC_pointvalues_v1_20261128.md'
    assert not doc.exists(),doc
    for c,b in output.items():
        p=HANDOFF/f'C38.2_caseC_{c}_pointvalues_v1_20261128.csv'
        assert not p.exists(),p
    lines=['# C38.2 Case C: LUW round-9 S1 point values (0°, 0D / 1D / 2D)',
           '', 'Status: three native A100 solves completed and host-verified under delegation #90042c3a; engineering point-value handoff, not wind-tunnel accuracy acceptance.',
           '',f'Run root: `{ROOT}`. Source SHA256.json: `{stage["input_manifest_sha256"]}`; all 15 input members matched the manifest before staging.',
           '', 'The assumed physical box is 500 x 300 x 150 m; the 2 m mesh is 500/2=250 by 300/2=150 by 150/2=75 cells. This box was an engineering choice, not a Case C primary-source domain. The LUW deck inherits the BG_1H round-9 physics, mean window and no-wall-model near-wall configuration; only geometry/inflow/box and the additional scalar-speed mean export changed. No wall parameters were tuned.',
           '', 'Coordinates: x positive downwind, y positive transverse, z positive upward. Signed u,v,w are time means in m/s in those axes. x_LUW=x_C38+250+2 m, y_LUW=y_C38+150+2 m; z is measured above the native effective ground wall. The (+2,+2) m horizontal offset was selected by STL-to-native-mask IoU, independently of observed wind. The separately accumulated scalar `scalar_speed_mean_mps` is mean_t sqrt(u(t)^2+v(t)^2+w(t)^2), NOT magnitude of the mean vector. The speed accumulator samples on precisely the vector mean steps. Numerical means are interpolated trilinearly at the S1 height above the native effective ground wall. A positive-weight solid support is flagged, not accepted as an unobstructed flow prediction.',
           '', 'Averaging starts after the inherited purge_avg=9960; nominal terminal run_nstep=14487 and stride=18. The actual number of samples from each solver log follows; the physical averaging duration was not independently verified. All z=2 m points are at the first near-wall cell scale, so wall treatment and unresolved subcell velocity gradients remain substantial limitations.',
           '', '| Case | Samples | Clamped points | Mixed-solid points | Native wall label (m) | Aggregate IoU by offset | CSV SHA256 | ZIP SHA256 |',
           '|---|---:|---:|---:|---:|---|---|---|']
    for c in CASES:
        d=details[c];m=d['meta'];io=m['registration']['aggregate_iou']
        lines.append(f'| {c} | {d["samples"]} | {m["clamped"]} | {m["mixed_solid"]} | {m["geometry_gate"]["ground_wall_label_m"]:.3f} | '+
                     ', '.join(f'{k}:{v:.5f}' for k,v in io.items())+f' | `{d["ack"]["csv_sha256"]}` | `{d["zip_sha256"]}` |')
    lines+=['', 'Files (CSV has 120 rows per configuration; full native-mask corner weights and flag details are in each ZIP member `extraction.json`):']
    for c in CASES:
        lines.append(f'- `C38.2_caseC_{c}_pointvalues_v1_20261128.csv` — SHA256 `{details[c]["ack"]["csv_sha256"]}`; source points SHA256 `{details[c]["ack"]["points_sha256"]}`; source mean VTK SHA256 `{details[c]["ack"]["vtk_sha256"]}`.')
    lines += ['',f'Controller upper-side usage estimate (allocation call through confirmed release): {upper:.4f} CU across {len(stops)} owned A100 session(s); per-session values and endpoint checks are in `~/luw_tmp/caseC_90042c3a_20261128/controller.log`. This is an estimate at the conservative A100 tariff, not an isolated billing receipt. Colab’s shared account balance is not a per-run charge.',
              '', 'Limitations: z=2 m at dx=2 m is near the first fluid layer; mixed-solid and clamped points must be interpreted separately. This is one seed/configuration per case, not an independently replicated sample. Native voxel gate, solver log and host SHA verification are archived in the case ZIPs. The Case C physical box and AF profile extension above the last measured 120 m are engineering assumptions; accuracy or cause of discrepancies is not inferred from these point values.', '']
    # All assertions above are complete before writing any deliverable.
    for c,b in output.items():
        p=HANDOFF/f'C38.2_caseC_{c}_pointvalues_v1_20261128.csv'
        with p.open('xb') as f:f.write(b)
        assert sha(p.read_bytes())==details[c]['ack']['csv_sha256']
    with doc.open('x') as f:f.write('\n'.join(lines))
    print('HANDOFF_VERIFIED',doc,'CU_upper',upper,'csv',[(c,len(output[c]),details[c]['ack']['csv_sha256']) for c in CASES])
if __name__=='__main__':main()
