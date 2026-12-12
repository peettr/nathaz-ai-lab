"""Training-date-only timing and geometry sensitivity; never reads observations."""
import json
from pathlib import Path
import subprocess
import sys
import time
from pyproj import Transformer
import xarray as xr
from stage_static import PROJ

root=Path('station_pilot_receipt')
check=json.loads(Path('station_coverage_900b3cc1.json').read_text())
inv=Transformer.from_crs(PROJ,4326,always_xy=True)
outfile=root/'timing.json'
records=[]
for s in check['stations']+[dict(check['stations'][4],station='OKC_reference')]:
    assert not s['embedding_missing']['2025'] and not s['terrain_missing']
    x,y=s['xy']; name=s['station']; w=12000 if name.endswith('_reference') else 7200
    region=Path(f'{name}.geojson')
    region.write_text(json.dumps({'type':'Polygon','coordinates':[[inv.transform(x+dx*w,y+dy*w) for dx,dy in [(-1,-1),(1,-1),(1,1),(-1,1),(-1,-1)]]]}))
    for model in ('vernier-det-ops','vernier-prob-hrrr-ops'):
        out=Path('pilot_'+name+'_'+model)
        start=time.monotonic()
        extra=['--members','32','--member-batch','2'] if 'prob' in model else []
        subprocess.run([sys.executable,'-u','-m','vernier.searchlight','models/'+model,'--data','static_store','--region',str(region),'--init','2025-11-05T12','--leads','6,12','--hrrr-cache','hrrr_cache','--device','cuda','--attn-fp32','true','--conv-chunk-px','192','--out',str(out)]+extra,check=True)
        elapsed=time.monotonic()-start
        with xr.open_zarr(out/'fields.zarr',consolidated=False) as ds:
            speeds=ds['wind_speed_mean'].interp(x=x,y=y).values.tolist()
        assert len(speeds)==1 and len(speeds[0])==2 and all(v>=0 for v in speeds[0])
        records.append(dict(station=name,model=model,process_seconds=elapsed,metrics=json.loads((out/'metrics.json').read_text()),speeds_m_s=speeds[0]))
        outfile.write_text(json.dumps(records,indent=2))
