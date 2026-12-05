"""S3a-T 三批合并描述（方案增补写定「只作描述」）。用法: python3 -I s3a_tail_pooled.py <r3_TS_dir> <r4_dir> <r5_dir> <out.json>"""
import sys,json,warnings,numpy as np
from scipy.stats import genpareto
warnings.filterwarnings('ignore')
ns={};exec(compile(open(__file__.rsplit('/',1)[0]+'/s3a_v2_analyze.py').read().split('out={}')[0].replace('TSD,SYD,OUT=sys.argv[1:4]','TSD,SYD,OUT=None,None,None'),'defs','exec'),ns)
W=[];[W.extend(ns['windows'](d,'TS')[0]) for d in sys.argv[1:4]];out={'windows':len(W)}
for lo,hi,lab in ((10,15,'10-15'),(15,20,'15-20'),(20,np.inf,'20+')):
    a=np.concatenate(ns['rho'](W,lo,hi));o={}
    for q in (.9,.95):
        u=np.quantile(a,q);y=a[a>u]-u;o[str(q)]=dict(n_exc=int(len(y)),xi=float(genpareto.fit(y,floc=0)[0]))
    out[lab]=o
print(out);json.dump(out,open(sys.argv[4],'w'),indent=1)
