"""L26.12 L4 省显存诊断（Lead 11-30 19:xx；总控 18:02 允许「不改数值的省显存办法」）。
同一输入（2021046N06142 初始场，H′ 第 1 场）跑原始整模型：CPU 参照 + 若干只改显存分配的 GPU 配置，逐元素比对。
用法：python diag.py cpu | python diag.py gpu <cfg>"""
import sys,json,time,subprocess,threading
from pathlib import Path
import numpy as np
R=Path('/content/l2612-input');O=Path('/content/l2612-diag');O.mkdir(exist_ok=True)
CFGS={
 'g0_default':dict(provider={},so={}),
 'g1_same':dict(provider={'arena_extend_strategy':'kSameAsRequested'},so={'pattern':False}),
 'g2_same_ws0':dict(provider={'arena_extend_strategy':'kSameAsRequested','cudnn_conv_use_max_workspace':'0'},so={'pattern':False}),
 'g3_official':dict(provider={'arena_extend_strategy':'kSameAsRequested'},so={'pattern':False,'reuse':False}),
}
def inp():
 p=O/'input.npz'
 if p.exists():d=np.load(p);return d['up'],d['sf']
 import xarray as xr
 ds=xr.open_zarr('gs://weatherbench2/datasets/era5/1959-2022-full_37-6h-0p25deg_derived.zarr',storage_options={'token':'anon'},chunks=None)
 s=ds.sel(time=np.datetime64('2021-02-15T00:00') if False else np.datetime64(json.load(open(R/'t0.json'))['time']))
 levs=[1000,925,850,700,600,500,400,300,250,200,150,100,50]
 up=np.stack([s[v].sel(level=levs).values for v in ['geopotential','specific_humidity','temperature','u_component_of_wind','v_component_of_wind']]).astype(np.float32)
 sf=np.stack([s[v].values for v in ['mean_sea_level_pressure','10m_u_component_of_wind','10m_v_component_of_wind','2m_temperature']]).astype(np.float32)
 if s['latitude'].values[0]<s['latitude'].values[-1]:up=up[...,::-1,:];sf=sf[...,::-1,:]
 up=np.ascontiguousarray(up);sf=np.ascontiguousarray(sf);np.savez(p,up=up,sf=sf);return up,sf
def run(mode,cfg=None):
 import onnxruntime as ort
 up,sf=inp();opts=ort.SessionOptions();opts.graph_optimization_level=ort.GraphOptimizationLevel.ORT_DISABLE_ALL   # same as H′
 peak=[0];stop=[False]
 if mode=='cpu':prov=['CPUExecutionProvider']
 else:
  c=CFGS[cfg];prov=[('CUDAExecutionProvider',c['provider'])]
  if c['so'].get('pattern') is False:opts.enable_mem_pattern=False
  if c['so'].get('reuse') is False:opts.enable_mem_reuse=False
  def mon():
   while not stop[0]:
    try:peak[0]=max(peak[0],int(subprocess.run('nvidia-smi --query-gpu=memory.used --format=csv,noheader,nounits',shell=True,capture_output=True,text=True).stdout.split()[0]))
    except Exception:pass
    time.sleep(.2)
  threading.Thread(target=mon,daemon=True).start()
 t=time.time();res={'mode':mode,'cfg':cfg}
 try:
  s=ort.InferenceSession(str(R/'pangu_weather_24.onnx'),opts,providers=prov);res['providers']=s.get_providers()
  t1=time.time();o=s.run(None,{'input':up,'input_surface':sf});res['sec_run1']=time.time()-t1
  t1=time.time();o2=s.run(None,{'input':up,'input_surface':sf});res['sec_run2']=time.time()-t1
  res['repeat_maxabs']=float(max(np.abs(o[0]-o2[0]).max(),np.abs(o[1]-o2[1]).max()))
  np.savez(O/f'out_{cfg or "cpu"}.npz',up=o[0],sf=o[1]);res['ok']=True
 except Exception as e:res['ok']=False;res['error']=repr(e)[:400]
 stop[0]=True;res['peak_mib']=peak[0];res['wall']=time.time()-t
 with open(O/'diag.jsonl','a') as f:f.write(json.dumps(res)+'\n')
 print(json.dumps(res),flush=True)
def compare():
 ref=np.load(O/'out_cpu.npz') if (O/'out_cpu.npz').exists() else None;outs={p.stem[4:]:np.load(p) for p in O.glob('out_g*.npz')};res={}
 def d(a,b):return {k:{'maxabs':float(np.abs(a[k]-b[k]).max()),'maxrel':float((np.abs(a[k]-b[k])/(np.abs(b[k])+1e-6)).max()),'msl_maxabs_pa':float(np.abs(a['sf'][0]-b['sf'][0]).max()) if k=='sf' else None} for k in ('up','sf')}
 for n,o in outs.items():
  if ref is not None:res[f'{n}_vs_cpu']=d(o,ref)
  for m,o2 in outs.items():
   if n<m:res[f'{n}_vs_{m}']=d(o,o2)
 (O/'compare.json').write_text(json.dumps(res,indent=1));print(json.dumps(res),flush=True)
if __name__=='__main__':
 if sys.argv[1]=='all':
  py=sys.executable
  for c in CFGS:subprocess.run([py,__file__,'gpu',c])
  subprocess.run([py,__file__,'cpu']);subprocess.run([py,__file__,'compare']);(O/'diag.done').write_text('ok\n')
 elif sys.argv[1]=='compare':compare()
 else:run(sys.argv[1],sys.argv[2] if len(sys.argv)>2 else None)
