"""D0c isolated Colab worker: safe checkpoint; full-frame extrema comparison."""
import os, io, zipfile, json, csv, hashlib, collections, re, sys, types, logging, datetime, statistics, time
from pathlib import Path
import numpy as np
import torch
import yaml
ROOT=Path('/content/d0c'); OUT=ROOT/'results'; OUT.mkdir(parents=True,exist_ok=True)
def digest(p):
 h=hashlib.sha256()
 with open(p,'rb') as f:
  for b in iter(lambda:f.read(1024*1024),b''):h.update(b)
 return h.hexdigest()
inputs=ROOT/'D0c_inputs.zip'; code=ROOT/'code_only.zip'; authors=ROOT/'author_bundle.zip'
assert digest(inputs)=='c8ef232ac744ceb525b4619b0a0bb5ef887be083a62dc656864e6026811f4cb5'
print('input hashes',*(f'{p.name}={digest(p)}' for p in (inputs,code,authors)),flush=True)
zi=zipfile.ZipFile(inputs);zc=zipfile.ZipFile(code);za=zipfile.ZipFile(authors)
meta=json.loads(zi.read('HybSR-TC/build_dataset/dataset/meta_data.json'))
rows_by_start=collections.defaultdict(list)
for m in meta:
 n='HybSR-TC/build_dataset/dataset/lq/'+Path(m['lq_path']).name
 if n in zi.namelist() and m['model']=='pangu1':rows_by_start[(m['typhoon_id'],m['start_dt'])].append(m)
# Released CSV filenames encode issue time, not valid time.
files={}
for n in za.namelist():
 if re.search(r'/test_TCs/intensity/data/\d+/[^/]+_\d{10}_[^/]+\.csv$',n,re.I):
  t=re.search(r'_(\d{10})_',Path(n).name)
  files.setdefault(t.group(1),[]).append(n)
print('matched starts',[(k,len(v),files.get(k[1])) for k,v in rows_by_start.items()],flush=True)
# Only trusted architecture source files are loaded, never setup.py or package init.
R=ROOT/'source';
for n in zc.namelist():
 if n in ['basicsr/archs/swinir_meta_arch.py','basicsr/archs/swinir_multi_var_time_window_meta_arch.py','basicsr/ops/meta_upscale/meta_upscale.py']:
  p=R/n;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(zc.read(n))
def pkg(name,path=None):
 m=types.ModuleType(name);m.__path__=[str(path)] if path else [];sys.modules[name]=m;return m
pkg('basicsr',R/'basicsr');u=pkg('basicsr.utils');u.get_root_logger=lambda *a,**k:logging.getLogger('d0c')
reg=types.ModuleType('basicsr.utils.registry')
class Reg:
 def register(self,*a,**k):return a[0] if a and callable(a[0]) else (lambda f:f)
reg.ARCH_REGISTRY=Reg();sys.modules['basicsr.utils.registry']=reg
arch=pkg('basicsr.archs',R/'basicsr'/'archs')
util=types.ModuleType('basicsr.archs.arch_util');util.to_2tuple=lambda x:(x,x) if not isinstance(x,tuple) else x;util.trunc_normal_=torch.nn.init.trunc_normal_;sys.modules[util.__name__]=util
pkg('basicsr.ops',R/'basicsr'/'ops');pkg('basicsr.ops.meta_upscale',R/'basicsr'/'ops'/'meta_upscale')
from basicsr.archs.swinir_multi_var_time_window_meta_arch import SwinIRMultiVarTimeWindowMetaUpsample as Net
cfg=yaml.safe_load((ROOT/'qc.yml').read_text());g=dict(cfg['network_g']);g.pop('type');g['img_size']=tuple(g['img_size'])
device='cuda' if torch.cuda.is_available() else 'cpu'
# Source line 508 pins pos_mat to CUDA; on CPU only redirect that allocation.
if device=='cpu':torch.Tensor.cuda=lambda self,*a,**kw:self
checkpoint=torch.load(io.BytesIO(zi.read('HybSR-TC/data/model/HybSR-TC_net_g_180000.pth')),weights_only=True,map_location='cpu')
variants={
 'qc':(cfg['datasets']['train']['lq_means'],cfg['datasets']['train']['lq_stds'],cfg['datasets']['train']['gt_means'],cfg['datasets']['train']['gt_stds']),
 'v1':([1003.8468,-1.3505579,0.041822255,299.55716],[7.4979014,7.2856636,8.168239,2.8918996],[1000.68567,-1.2345297,0.35124674,299.92273],[9.900892,11.559851,12.790397,3.2633626])}
for key in variants:variants[key]=[np.asarray(a,dtype=np.float32) for a in variants[key]]

def csv_time(v):
 s=str(v).strip();
 try:return datetime.datetime.fromisoformat(s.replace('Z','+00:00')).strftime('%Y%m%d%H')
 except ValueError:return ''.join(c for c in s if c.isdigit())[:10]
def author_rows(start):
 out=[]
 for n in files.get(start,[]):
  out.extend((n,x) for x in csv.DictReader(io.StringIO(za.read(n).decode('utf-8-sig'))))
 return {csv_time(x['time']):(n,x) for n,x in out}
results=[];series=[];summary=[]
for weight_key in ('params_ema','params'):
 model=Net(**g).to(device).eval();model.load_state_dict(checkpoint[weight_key],strict=True)
 for variant,(lqm,lqs,gtm,gts) in variants.items():
  for case,start in sorted(rows_by_start):
   is_sample=case=='2025wp01'; refs=author_rows(start)
   if not refs and not is_sample:continue
   group=sorted(rows_by_start[(case,start)],key=lambda x:x['cur_dt'])[:29]
   if len(group)!=29:print('skip non29',case,start,len(group),flush=True);continue
   raw=np.stack([np.load(io.BytesIO(zi.read('HybSR-TC/build_dataset/dataset/lq/'+Path(m['lq_path']).name)))[:4] for m in group])
   norm=((raw-lqm[None,:,None,None])/lqs[None,:,None,None]).astype(np.float32)
   with torch.inference_mode():
    y=model(torch.from_numpy(norm[None]).to(device)).squeeze(0).cpu().numpy()
   y=y*gts[None,:,None,None]+gtm[None,:,None,None]
   for i,m in enumerate(group):
    slp=float(np.min(y[i,0]));wind=float(np.max(np.hypot(y[i,1],y[i,2])))
    base=dict(case=case,start=start,valid=m['cur_dt'],weight_key=weight_key,normalization=variant,sr_min_slp=slp,sr_max_wind_speed=wind)
    if is_sample:series.append(base)
    if m['cur_dt'] in refs:
     n,a=refs[m['cur_dt']]
     base.update(author_csv=Path(n).name,author_sr_min_slp=float(a['sr_min_slp']),author_sr_max_wind_speed=float(a['sr_max_wind_speed']),delta_slp=slp-float(a['sr_min_slp']),delta_wind=wind-float(a['sr_max_wind_speed']),lq_raw_slp=float(raw[i,0].min()),lq_raw_wind=float(np.hypot(raw[i,1],raw[i,2]).max()),author_lq_slp=float(a['lq_min_slp']),author_lq_wind=float(a['lq_max_wind_speed']))
     results.append(base)
   print('computed',weight_key,variant,case,start,'frames',len(group),'matched',sum(m['cur_dt'] in refs for m in group),flush=True)
 def stat(rows,field):return dict(median=statistics.median(abs(r[field]) for r in rows),max=max(abs(r[field]) for r in rows)) if rows else None
 keys={(r['case'],r['start']) for r in results if r['weight_key']==weight_key and r['normalization']==variant}
 for case,start in sorted(keys)+[('ALL','ALL')]:
  selected=[r for r in results if r['weight_key']==weight_key and r['normalization']==variant and ((case,start)==('ALL','ALL') or (r['case'],r['start'])==(case,start))]
  summary.append(dict(weight_key=weight_key,normalization=variant,case=case,start=start,n=len(selected),pressure=stat(selected,'delta_slp'),wind=stat(selected,'delta_wind'),lq_pressure=stat(selected,'lq_raw_slp') if False else None))
 print('variant finished',weight_key,variant,'comparisons',len(results),flush=True)

def dump_csv(path,rs):
 if not rs:return
 with open(path,'w',newline='') as f:
  w=csv.DictWriter(f,fieldnames=list(rs[0]));w.writeheader();w.writerows(rs)
dump_csv(OUT/'per_time.csv',results);dump_csv(OUT/'2025wp01_series.csv',series)
(OUT/'summary.json').write_text(json.dumps(dict(summary=summary,source_hashes={p.name:digest(p) for p in (inputs,code,authors)},cuda=device,torch=torch.__version__,matched_starts=[list(k) for k in sorted({(r['case'],r['start']) for r in results})]),ensure_ascii=False,indent=2))
print('DONE',len(results),len(series),flush=True)
