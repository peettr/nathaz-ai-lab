"""Strict public-checkpoint evaluation on a single full input sequence."""
import hashlib, logging, sys, types
from pathlib import Path
import numpy as np

WREL='data/model/HybSR-TC_net_g_180000.pth'
YREL='super_resolution/options/train/SwinIR/train_SwinIRGAN_multi_var_time_window_meta_upscale_typhoon_qc.yml'
PINS={WREL:'9282f082f81b677effe17cf17dee4fc0936e0ebf4a3e12f902f3881b0263c87a',YREL:'0b7c620812f662d3b4aa4bb28b3343c89907226f98937fde98cf942e2b1cce77'}

def sha(path):
    with Path(path).open('rb') as f: return hashlib.file_digest(f,'sha256').hexdigest()

def digest(x):
    return hashlib.sha256(np.ascontiguousarray(x,dtype='<f4').tobytes()).hexdigest()

def extrema(x):
    assert x.shape[:2]==(29,4) and np.isfinite(x).all()
    return x[:,0].min(axis=(1,2)), np.hypot(x[:,1],x[:,2]).max(axis=(1,2))

def init_sr(bundle, device):
    import torch, yaml
    bundle=Path(bundle)
    assert all(sha(bundle/k)==v for k,v in PINS.items())
    torch.set_num_threads(8 if device=='cpu' else 1)
    torch.set_num_interop_threads(1)
    torch.backends.cuda.matmul.allow_tf32=False
    torch.backends.cudnn.allow_tf32=False
    if device=='cuda': assert 'T4' in torch.cuda.get_device_name(0)
    r=bundle/'super_resolution/basicsr'
    def pkg(name,path=None):
        m=types.ModuleType(name); m.__path__=[str(path)] if path else []; sys.modules[name]=m; return m
    class Registry:
        def register(self,*args,**kwargs):
            return args[0] if args and callable(args[0]) else lambda f:f
    pkg('basicsr',r); pkg('basicsr.utils').get_root_logger=lambda *a,**kw:logging.getLogger('g0c')
    pkg('basicsr.utils.registry').ARCH_REGISTRY=Registry()
    pkg('basicsr.archs',r/'archs'); u=pkg('basicsr.archs.arch_util')
    u.to_2tuple=lambda v:v if isinstance(v,tuple) else (v,v); u.trunc_normal_=torch.nn.init.trunc_normal_
    pkg('basicsr.ops',r/'ops'); pkg('basicsr.ops.meta_upscale',r/'ops/meta_upscale')
    from basicsr.archs.swinir_multi_var_time_window_meta_arch import SwinIRMultiVarTimeWindowMetaUpsample as Net
    cfg=yaml.safe_load((bundle/YREL).read_text()); g=dict(cfg['network_g']); assert g.pop('type')==Net.__name__
    g['img_size']=tuple(g['img_size']); old=torch.Tensor.cuda
    try:
        if device=='cpu': torch.Tensor.cuda=lambda self,*a,**kw:self
        net=Net(**g).to(device).eval()
    finally:
        torch.Tensor.cuda=old
    state=torch.load(bundle/WREL,weights_only=True,map_location='cpu')
    net.load_state_dict(state['params_ema'],strict=True); del state
    train=cfg['datasets']['train']
    m,s,M,S=[np.asarray(train[k],dtype=np.float32)[None,:,None,None] for k in ('lq_means','lq_stds','gt_means','gt_stds')]
    assert all(x.shape==(1,4,1,1) and np.isfinite(x).all() for x in (m,s,M,S)) and (s>0).all() and (S>0).all()
    def predict(lq):
        assert lq.shape==(29,4,21,21) and lq.dtype==np.float32 and np.isfinite(lq).all()
        with torch.inference_mode():
            out=net(torch.from_numpy(((lq-m)/s)[None]).to(device)).cpu().numpy()[0]*S+M
        assert out.shape==(29,4,210,210) and np.isfinite(out).all()
        return out
    return predict,dict(torch=str(torch.__version__),device=torch.cuda.get_device_name(0) if device=='cuda' else 'CPU',pins=PINS)
