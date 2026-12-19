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
from vernier.searchlight import main
from vernier.inference import model as vm
from functools import lru_cache
vm.load_checkpoint_snapshot=lru_cache(maxsize=1)(vm.load_checkpoint_snapshot)
import math,os
shared=sys.argv[1]=='shared'
for s in check['stations']:
    assert not s['embedding_missing']['2025'] and not s['terrain_missing']
    x,y=s['xy']; name=s['station']; w=12000 if name.endswith('_reference') else 7200
    region=Path(f'{name}.geojson')
    region.write_text(json.dumps({'type':'Polygon','coordinates':[[inv.transform(x+dx*w,y+dy*w) for dx,dy in [(-1,-1),(1,-1),(1,1),(-1,1),(-1,-1)]]]}))
    out=Path(sys.argv[1]+'_'+name)
    args=['models/vernier-det-ops','--data','static_store','--region',str(region),'--init','2025-11-05T12','--leads','6,12,24,48','--hrrr-cache','hrrr_cache','--device','cuda','--attn-fp32','true','--conv-chunk-px','192','--out',str(out)]
    start=time.monotonic()
    if shared: main(args)
    else: subprocess.run([sys.executable,'-u','-m','vernier.searchlight']+args,check=True)
    with xr.open_zarr(out/'fields.zarr',consolidated=False) as ds:
        speeds=ds.wind_speed_mean.interp(x=x,y=y).values[0].tolist()
    assert len(speeds)==4 and all(math.isfinite(v) and v>=0 for v in speeds)
    records.append(dict(station=name,speeds=speeds,seconds=time.monotonic()-start,pid=os.getpid()))
    (root/(sys.argv[1]+'.json')).write_text(json.dumps(records,indent=2))
if not shared:
    prior=json.loads((root/'shared.json').read_text())
    assert len(prior)==len(records)==12 and [a['station'] for a in prior]==[a['station'] for a in records]
    delta=[abs(v-w) for a,b in zip(prior,records) for v,w in zip(a['speeds'],b['speeds'])]
    print('max_abs',max(delta),'exact',delta.count(0),flush=True)
    assert max(delta)<=1e-4
