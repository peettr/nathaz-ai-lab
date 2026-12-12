import json
from pathlib import Path
import numpy as np
import zarr
models=('vernier-det-ops','vernier-prob-hrrr-ops')
out={}
for name,members in zip(models,(1,32)):
    folder=Path('topanga_'+name)
    a=zarr.open_group(str(folder/'fields.zarr'), mode='r')['wind_speed']
    assert a.shape[:3]==(1,1,members), a.shape
    f=np.asarray(a[:]); n=int(np.isfinite(f).sum()); assert n>0
    assert np.nanmin(f)>=0
    out[name]=dict(shape=a.shape,finite=n,min=float(np.nanmin(f)),max=float(np.nanmax(f)),metrics=json.loads((folder/'metrics.json').read_text()))
Path('receipt/outputs.json').write_text(json.dumps(out,indent=2))
