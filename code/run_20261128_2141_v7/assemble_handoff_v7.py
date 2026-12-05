#!/usr/bin/env python3
"""After controller terminal success, verify native evidence and make C-group English handoff."""
import csv, hashlib, io, json, math, pathlib, zipfile, datetime
R=pathlib.Path(__file__).resolve().parent
DEST=R.parents[2]/'04_Handoffs'/('C38.2_caseC_pointvalues_v1_'+datetime.datetime.now().strftime('%Y%m%d')+'.md')

def sha(data): return hashlib.sha256(data).hexdigest()
def csvcheck(data):
    rows=list(csv.DictReader(io.StringIO(data.decode('utf-8'))))
    assert len(rows)==120 and len({r['point_id'] for r in rows})==120
    for row in rows:
        for key in ('u_mean_mps','v_mean_mps','w_mean_mps','scalar_speed_mean_mps'):
            assert math.isfinite(float(row[key])),(row['point_id'],key)
    return rows

def main():
    assert not DEST.exists(),DEST
    results=[]
    for label in ('0D','1D','2D'):
        roots=[p for p in R.glob('attempt_[0-9][0-9]') if (p/f'{label}_result.zip').is_file()]
        assert len(roots)==1,(label,roots)
        run=roots[0]; zipfile_path=run/f'{label}_result.zip'
        ack=json.loads((run/f'{label}.ack.json').read_text()); blob=zipfile_path.read_bytes()
        assert sha(blob)==ack['zip_sha256']
        with zipfile.ZipFile(io.BytesIO(blob)) as z:
            assert z.testzip() is None
            name=f'caseC_{label}_pointvalues.csv'; data=z.read(name); rows=csvcheck(data)
            meta=json.loads(z.read('extraction.json'))
            geom=json.loads(z.read(f'{label}_geometry_gate.json'))
            k10=json.loads(z.read(f'{label}_k10_diagnostic.json'))
            assert meta['point_count']==ack['point_count']==120
            assert sha(data)==ack['csv_sha256']==meta['csv_sha256']
            assert meta['registration']['selected_offset_xy_m']==geom['registration']['selected_offset_xy_m']==[2,2]
            evidence=meta['registration']['centroid_tiebreak_evidence']
            assert len(evidence)==(8 if label=='0D' else 9)
            assert all(all(d>0 for d in e['delta_xy_m']) for e in evidence)
            assert len(k10['cells'])==50
            assert len(k10['source_vtk_sha256'])==64 # gate and full-run fields are separate
            assert meta['clamped']==sum(r['clamped']=='True' for r in rows)
            assert meta['mixed_solid']==sum(r['mixed_solid']=='True' for r in rows)
            out=R/name
            with out.open('xb') as f:f.write(data)
            assert sha(out.read_bytes())==ack['csv_sha256']
            results.append((label,run,ack,meta,k10,evidence,out))
    text=['# C38.2 Case C (0°): LUW round-9 point values, v7', '',
          'Three configurations are 0D, 1D and 2D, each with 120 unique measurement IDs. This is a numerical transfer, not an accuracy validation.',
          'Domain 500 × 300 × 150 m, dx=2 m (250 × 150 × 75 cells); this box is an engineering assumption, not an independently sourced Case C prescription.',
          'The C38.2 point table supplies (x,y,z) in metres, where z is AGL. Solver x=x_C38+250+2 m and y=y_C38+150+2 m. Solver u, v, w align with increasing solver x, y, z, respectively. VTK z=z_numerical_wall+z_AGL, clamped to the first-fluid label if lower.',
          'S1 sampling uses trilinear weights on the native mean field; positive-weight solid corners are retained as numeric mixed-support values and flagged, not accepted as clear-fluid predictions. The fourth component is the time mean of instantaneous scalar speed, not the magnitude of mean velocity.',
          'Horizontal registration was selected independently in each geometry by aggregate STL/native-fluid-mask IoU; ties follow the frozen BG-v4 per-component positive centroid displacement rule before velocity sampling.',
          'The 2 m nominal height lies about one lattice spacing above the numerical wall and is sensitive to native solid support; consult each CSV and extraction metadata.',
          'All SHA256 strings below were recomputed from the downloaded archives and copied CSVs.', '']
    for label,run,ack,meta,k10,centroids,out in results:
        text.extend([f'## {label}',
                     f'- File: `{out}`; SHA256: `{sha(out.read_bytes())}`; 120 rows.',
                     f'- Source input points SHA256: `{ack["points_sha256"]}`; remote VTK SHA256: `{ack["vtk_sha256"]}`; ZIP SHA256: `{ack["zip_sha256"]}`.',
                     f'- Selected horizontal offset: {meta["selected_offset_xy_m"]} m; IoU maxima: {meta["registration"]["max_iou_candidates_xy_m"]}; full IoU evidence: `{run / (label+"_result.zip")}` / `{label}_geometry_gate.json`.',
                     f'- Ground wall label: {meta["geometry_gate"]["ground_wall_label_m"]} m; clipped points: {meta["clamped"]}/120; mixed-solid points: {meta["mixed_solid"]}/120.',
                     f'- k=10 (0 m label) residual fluid cells: {len(k10["cells"])}; vertical fluid-face connections to k=11: {k10["k11_face_connections"]}. Coordinates and per-cell adjacency: `{run / (label+"_result.zip")}` / `{label}_k10_diagnostic.json`.',
                     '- At open-ground gate columns the first fluid label and numerical-wall position follow the native VTK fluid classification. The k=10 residual cells may locally alter the first-fluid support at their coordinates, hence inspect interpolation corners in extraction.json before interpreting any 2 m point there.',
                     '- Per-component centroids (STL xy -> native xy; delta xy), metres:'])
        for q in centroids:text.append(f'  - {q["building_component"]}: {q["stl_centroid_xy_m"]} -> {q["native_centroid_xy_m"]}; Δ={q["delta_xy_m"]}')
        text.append('')
    text += ['## Temporal window and usage','The executed decks request run_nstep=14487, purge_avg=9960, purge_avg_stride=18. The actual terminal step, sample count and creation-to-stop GPU usage MUST be checked from solver and controller logs before external release; this draft is not itself a billing receipt.','']
    with DEST.open('x') as f:f.write('\n'.join(text))
    print('verified cases',[(x[0],x[3]['point_count'],x[3]['clamped'],x[3]['mixed_solid']) for x in results]);print(DEST)
if __name__=='__main__':main()
