"""One T4 checkpoint replay; compare same-input intensity outputs to CRC."""
import argparse, json
from pathlib import Path
import numpy as np
from g0c_sr import init_sr, digest, extrema

CASE='2021wp20_2021092400'

def main():
    p=argparse.ArgumentParser()
    p.add_argument('bundle'); p.add_argument('author_input'); p.add_argument('out')
    a=p.parse_args()
    x=np.load(a.author_input,allow_pickle=False)
    predict, prov=init_sr(a.bundle,'cuda')
    import torch, time
    t=time.monotonic(); y=predict(x); torch.cuda.synchronize()
    pp,vv=extrema(y)
    result=dict(case=CASE,input_sha256=digest(x),runtime=prov,wall_s=time.monotonic()-t,
                t4_sr_min_slp=pp.tolist(),t4_sr_max_wind=vv.tolist())
    with Path(a.out).open('x') as f: json.dump(result,f,indent=2,allow_nan=False)
    print('G0c T4 real forward complete',result['input_sha256'],flush=True)

if __name__=='__main__': main()
