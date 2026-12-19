import csv,json,hashlib,io
from pathlib import Path
import numpy as np
from pilot_io import decimate
from instantiate_geometry_v2 import frame
from frame_linear_graph import build
from metric import grade

def checked(p,h):
  if p.resolve()!=p.absolute():raise PermissionError(p)
  b=p.read_bytes()
  if hashlib.sha256(b).hexdigest()!=h:raise ValueError(p)
  return b

def geometry():
  p=Path(__file__).with_name("geometry_manifest.csv")
  return {r["geometry_id"]:r for r in csv.DictReader(checked(p,"373bf796c19a3e62ef91de2b75e482a7496549b8edef128108e1e885705a688e").decode().splitlines()) if r["family"]=="frame"}

def response(r,n):
  if r["split"] not in ("validation",):raise PermissionError()
  y=np.load(io.BytesIO(checked(Path(r["path"]),r["sha256"])),allow_pickle=False)
  if r["hz"]==500:y=decimate(y,slice(n,2*n),5)[0]
  elif r["hz"]!=100:raise ValueError("rate")
  if y.shape!=((4001 if r["kind"]=="EQ" else 60001),2*n+1) or not np.isfinite(y).all():raise ValueError("response")
  return y

Dataset=None
