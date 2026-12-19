"""CRC task: consume fixed roster slice and the validated G0b A pipeline."""
import argparse, csv, datetime as dt, hashlib, json, logging, os, sys, types
from pathlib import Path
import numpy as np
import pangu_lq as p
import g0_r2_diagnose as d
from g0b_run import MODELS, UP, SF, LEADS, model_hours

BUNDLE=Path('/groups/kareem/[用户]/L26.28_D0b_20261128/x/HybSR-TC')
Y=BUNDLE/'super_resolution/options/train/SwinIR/train_SwinIRGAN_multi_var_time_window_meta_upscale_typhoon_qc.yml'
W=BUNDLE/'data/model/HybSR-TC_net_g_180000.pth'
PLAN='098036f01756d01716e45cfc3fdf41bd039cc84c614aefc0bcf5d88b2e5c9b0a'

def init_sr():
    import torch, yaml
    torch.set_num_threads(min(8,int(os.environ['NSLOTS'])))
    torch.set_num_interop_threads(1)
    R=BUNDLE/'super_resolution/basicsr'
    def pkg(name,path=None):
        m=types.ModuleType(name);m.__path__=[str(path)] if path else [];sys.modules[name]=m;return m
    class Reg:
        def register(self,*a,**kw):return a[0] if a and callable(a[0]) else lambda f:f
    pkg('basicsr',R); u=pkg('basicsr.utils');u.get_root_logger=lambda *a,**kw:logging.getLogger('p1')
    reg=pkg('basicsr.utils.registry');reg.ARCH_REGISTRY=Reg()
    pkg('basicsr.archs',R/'archs');util=pkg('basicsr.archs.arch_util')
    util.to_2tuple=lambda x:x if isinstance(x,tuple) else (x,x);util.trunc_normal_=torch.nn.init.trunc_normal_
    pkg('basicsr.ops',R/'ops');pkg('basicsr.ops.meta_upscale',R/'ops/meta_upscale')
    from basicsr.archs.swinir_multi_var_time_window_meta_arch import SwinIRMultiVarTimeWindowMetaUpsample as Net
    cfg=yaml.safe_load(Y.read_text());g=dict(cfg['network_g']);assert g.pop('type')==Net.__name__;g['img_size']=tuple(g['img_size'])
    old=torch.Tensor.cuda
    try:
        torch.Tensor.cuda=lambda self,*a,**kw:self
        net=Net(**g).cpu().eval()
    finally:torch.Tensor.cuda=old
    state=torch.load(W,weights_only=True,map_location='cpu');net.load_state_dict(state['params_ema'],strict=True)
    train=cfg['datasets']['train']; const=[np.asarray(train[key],dtype=np.float32)[None,:,None,None] for key in ('lq_means','lq_stds','gt_means','gt_stds')]
    def predict(lq):
        m,s,M,S=const
        with torch.inference_mode():out=net(torch.from_numpy(((lq-m)/s)[None])).numpy()[0]*S+M
        return out
    return predict, torch.__version__

def extrema(x):
    assert x.ndim==4 and x.shape[:2]==(29,4) and np.isfinite(x).all()
    return x[:,0].min(axis=(1,2)),np.hypot(x[:,1],x[:,2]).max(axis=(1,2))

def lines(lq, predict):
    import torch
    assert lq.shape==(29,4,21,21)
    sr=predict(lq); assert sr.shape==(29,4,210,210)
    bil=torch.nn.functional.interpolate(torch.from_numpy(lq),size=(210,210),mode='bilinear',align_corners=False).numpy()
    return dict(sr=extrema(sr),pangu=extrema(lq),bilinear=extrema(bil))

def forward(row,sessions):
    sid,issue=row['typhoon_id'],row['init_utc'];p.CASES={sid:issue}
    sf,sm=d.gfs(sid);up,um=d.gfs(sid,upper=True)
    assert sm['source']==um['source'] and sm['index_sha256']==um['index_sha256']
    for x,shape in [(up,UP),(sf,SF)]: assert x.shape==shape and x.dtype==np.float32 and np.isfinite(x).all()
    hh=lambda x:hashlib.sha256(memoryview(np.ascontiguousarray(x,dtype='<f4')).cast('B')).hexdigest()
    meta=dict(surface=sm,upper=um,surface_f32_sha256=hh(sf),upper_f32_sha256=hh(up))
    du,ds=up,sf; center=(float(row['seed_lat']),float(row['seed_lon'])); patches=[]; info=[]; calls={6:0,24:0}
    for h in LEADS:
        mh=model_hours('A',h)
        if mh:
            s,n=sessions[mh];u,x=(du,ds) if mh==24 else (up,sf)
            up,sf=s.run(None,{n[UP]:u,n[SF]:x});calls[mh]+=1
            if mh==24:du,ds=up,sf
        assert up.shape==UP and sf.shape==SF and np.isfinite(sf).all()
        patch,lat,lon,center,edge=p.grid_sample(sf,center,h==0)
        patches.append(np.concatenate((patch,lat[None],lon[None]))[:,::-1,:]);info.append((*center,edge))
    assert calls=={6:21,24:7};meta['calls']=calls
    return np.ascontiguousarray(patches,dtype=np.float32),info,meta

def main():
    import onnxruntime as ort
    a=argparse.ArgumentParser();a.add_argument('--task',type=int,required=True);a.add_argument('--chunk',type=int,required=True);a.add_argument('--roster-sha',required=True);args=a.parse_args()
    assert p.sha(Path('plan.md'))==PLAN
    assert p.sha(Path('roster.csv'))==args.roster_sha
    with open('roster.csv',newline='') as f:all_rows=list(csv.DictReader(f))
    batch=all_rows[(args.task-1)*args.chunk:args.task*args.chunk]; assert batch and args.task>=1
    with open('model_files.sha256') as f:pins={path:digest for digest,path in (l.strip().split(maxsplit=1) for l in f if l.strip())}
    assert str(Y) in pins and str(W) in pins and len(pins)>=5
    for path,digest in pins.items(): assert p.sha(Path(path))==digest,path
    predict,torch_version=init_sr()
    so=ort.SessionOptions();so.enable_cpu_mem_arena=False;so.enable_mem_pattern=False
    so.intra_op_num_threads=min(8,len(os.sched_getaffinity(0)),int(os.environ['NSLOTS']));so.inter_op_num_threads=1
    so.graph_optimization_level=ort.GraphOptimizationLevel.ORT_DISABLE_ALL
    sessions={}
    for h,digest in MODELS.items():
        path=d.OLD/f'pangu_weather_{h}.onnx';assert p.sha(path)==digest
        s=ort.InferenceSession(str(path),so,providers=['CPUExecutionProvider']);s.disable_fallback();assert s.get_providers()==['CPUExecutionProvider']
        names={tuple(x.shape):x.name for x in s.get_inputs()};assert set(names)=={UP,SF};sessions[h]=(s,names)
    for r in batch:
        stem=r['typhoon_id']+'_'+r['init_utc'];print('start',stem,flush=True)
        cube,info,meta=forward(r,sessions);res=lines(np.ascontiguousarray(cube[:,:4]),predict)
        with open(stem+'.npy','xb') as f:np.save(f,cube,allow_pickle=False)
        start=dt.datetime.strptime(r['init_utc'],'%Y%m%d%H');rows=[]
        for i,h in enumerate(LEADS):
            lat,lon,edge=info[i]; rt=dict(typhoon_id=r['typhoon_id'],sid=r['sid'],init_utc=r['init_utc'],valid_utc=(start+dt.timedelta(hours=h)).strftime('%Y%m%d%H'),lead_h=h,center_lat=lat,center_lon=lon,search_edge=edge)
            for name,(slp,wind) in res.items():rt.update({name+'_min_slp_hpa':float(slp[i]),name+'_max_wind_ms':float(wind[i])})
            rows.append(rt)
        with open(stem+'.csv','x',newline='') as f:
            w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
        meta.update(dict(roster_sha256=args.roster_sha,ort=ort.__version__,torch=torch_version,pins=pins,models=MODELS,shape=list(cube.shape),channels=['slp_hpa','u10_ms','v10_ms','t2m_k','lat_deg_north','lon_deg_east_mod360'],lat_orientation='south-to-north after row reversal',interpolation='torch bilinear, align_corners=False',outputs={e:p.sha(Path(stem+e)) for e in ('.csv','.npy')}))
        with open(stem+'.json','x') as f:json.dump(meta,f,indent=2,allow_nan=False)
        print('complete',stem,flush=True)

if __name__=='__main__':main()
