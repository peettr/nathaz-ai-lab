"""THE single judgment run of envcheck_v4.py (card v4.2 + addenda 1-4). Writes only under /users/[用户]/R23.4c_envcheck_v1."""
import sys,json,pathlib,hashlib,datetime as dt,warnings
warnings.simplefilter('ignore')
D=pathlib.Path('/users/[用户]/R23.4c_envcheck_v1');G=pathlib.Path('/groups/kareem/[用户]/WRF/petw_runs/lab_K_gc37x')
H=lambda f:hashlib.sha256(pathlib.Path(f).read_bytes()).hexdigest()
def frozen(dirpath,listing):
    rows=[l.split() for l in pathlib.Path(dirpath,listing).read_text().splitlines() if l.strip()]
    return {n:(h==H(pathlib.Path(dirpath,n))) for h,n in rows}
pre=dict(impl_groups=H(G/'envcheck_v4_impl/envcheck_v4.py'),impl_copy=H(D/'impl/envcheck_v4.py'),
 FROZEN_v4_groups=frozen(G/'envcheck_v1/gate_v4_sealed/final','FROZEN_v4.sha256'),FROZEN_S_groups=frozen(G/'envcheck_v1/gate_v4_sealed/final_S','FROZEN_S.sha256'),
 FROZEN_v4_copy=frozen(D/'sealed/final','FROZEN_v4.sha256'),FROZEN_S_copy=frozen(D/'sealed/final_S','FROZEN_S.sha256'),
 copy_lists_equal=(G/'envcheck_v1/gate_v4_sealed/final/FROZEN_v4.sha256').read_bytes()==(D/'sealed/final/FROZEN_v4.sha256').read_bytes() and (G/'envcheck_v1/gate_v4_sealed/final_S/FROZEN_S.sha256').read_bytes()==(D/'sealed/final_S/FROZEN_S.sha256').read_bytes())
WANT='6d443ea83c662d521d2dcf56f55530be64742c540c8ad103e2aca5c7fdcf1aee'
okpre=pre['impl_groups']==WANT==pre['impl_copy'] and all(pre['FROZEN_v4_groups'].values()) and all(pre['FROZEN_S_groups'].values()) and all(pre['FROZEN_v4_copy'].values()) and all(pre['FROZEN_S_copy'].values()) and pre['copy_lists_equal']
print('precheck',okpre,json.dumps(pre));
if not okpre: sys.exit(5)
lock=D/'JUDGE_RAN.lock'
with lock.open('x') as f: f.write(dt.datetime.now().isoformat())
sys.path[:0]=[str(D/'impl'),str(D/'sealed/final_S'),str(D/'sealed/final'),str(D/'rules')]
import numpy as np,envcheck_v4 as E,questions_v4 as Q,questions_field_v4 as QF,questions_S as S,real_cases as R
res=dict(start=dt.datetime.now().isoformat(),precheck=pre)
def safe(name,fn):
    try: res[name]=fn()
    except Exception as e: import traceback;res[name]={'__crash__':dict(ok=False,err=traceback.format_exc()[-1500:])}
safe('items23_ideal',lambda:Q.run(E.column));safe('item3_real',lambda:R.cells(E.column,Q.truth));safe('item4_field',lambda:QF.run(E.field_qc))
safe('S',lambda:S.run(E.column,E.to31,E.surface_pressure,E.field_qc))
def flat(x,pre=''):
    for k,v in x.items():
        if isinstance(v,dict) and 'ok' in v: yield pre+k,v
        elif isinstance(v,dict): yield from flat(v,pre+k+' / ')
cells=list(flat({k:res[k] for k in('items23_ideal','item3_real','item4_field','S')}))
bad=[(k,v) for k,v in cells if not v['ok'] or v.get('strict') is False]
res['summary']=dict(cells=len(cells),fail=len(bad),gate_pass=len(bad)==0,end=dt.datetime.now().isoformat())
f=D/f"JUDGE_{dt.datetime.now():%Y%m%dT%H%M%S}.json";json.dump(res,f.open('x'),ensure_ascii=False,indent=1,default=str)
print(f.name,res['summary'])
for k,v in bad: print('FAIL',k,{a:v.get(a) for a in('truth','got','err','msgs') if a in v})
