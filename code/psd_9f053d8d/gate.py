from production_wave import ROOT,load_wind,force_data,build,DT,wind_sample,ensemble_ratio,emit
from instantiate_geometry_v2 import frame
import csv,numpy as np
from pathlib import Path
plan=Path(__file__).with_name('cases.txt').read_text().splitlines()
def run():
    read=lambda f:list(csv.DictReader(open(ROOT/f,newline='')))
    geom={r['geometry_id']:r for r in read('geometry_manifest.csv') if r['family']=='frame'}
    assert len(geom)==240 and len(plan)==len(set(plan))==33
    entries=read('wind_seeds.csv')
    seeds={(r['geometry_id'],int(r['wind_index'])):int(r['seed']) for r in entries}
    expected={(case,j) for case in geom for j in range(1,10)}
    if len(entries)!=len(expected) or set(seeds)!=expected or len(set(seeds.values()))!=len(entries):
        raise ValueError('frozen wind seed inventory failed')
    wind=load_wind(); failed=['F083']
    for case in plan:
        row=geom[case];assert row['split']=='train' and case not in failed
        g=frame(row);graph=build(g,1.)
        nodes=[min(graph['floors'][i],key=lambda item:item[1]['x_m'])[0] for i in sorted(graph['floors'])]
        assert len(nodes)==int(row['floor_count'])
        raw=force_data('wind',wind,g,graph,nodes,None)
        z=np.asarray([graph['xy'][j][1] for j in nodes]); powers=[]; targets=[]
        from chi2_gate import load_bands, wide_setup, wide_power, evaluate
        bands=load_bands(ROOT/'production_tolerance_frozen.csv')
        masks,target=wide_setup(raw,z,DT,bands)
        for j in range(1,10):
            vals,_,_=wind_sample(raw,z,DT,seeds[case,j],band_values=True)
            power=wide_power(vals,DT,masks)
            del vals
            if not np.isfinite(power).all() or not np.isfinite(target).all() or np.any(target<=0):
                raise ValueError('invalid PSD band energy')
            powers.append(power); targets.append(target)
            emit(stage='spectrum_sample',case=case,index=j,seed=seeds[case,j],by_band_floor=(power/target).tolist())
        ratio=ensemble_ratio(powers,targets)
        ok=evaluate(ratio,bands)
        emit(stage='spectrum_gate',case=case,seeds=[seeds[case,j] for j in range(1,10)],bands=bands,by_band_floor=ratio.tolist(),passed=ok)
        if not ok:
            failed.append(case)
            if len(failed)>3:
                emit(stage='stop',excluded=failed);raise SystemExit(23)
    emit(stage='done',count=len(plan),excluded=failed)
if __name__=='__main__':run()
