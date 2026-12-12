import json,pathlib,sys
D=pathlib.Path('/users/[用户]/R23.4c_envcheck_v1');sys.path.insert(0,str(D/'rules'));import igra_v4 as G
import numpy as np
def cases():
    sel=[r for r in map(json.loads,(D/'ledger_test.jsonl').open()) if r.get('verdict')=='合格'][:3];out={}
    for r in sel:
        z=D/'igra'/f"{r['station']}-data.txt.zip";k=tuple(r['date']);c,why=G.column(next(G.records(z,{k}))[2],True);assert why=='合格'
        out[f"{r['station']} {k[0]}-{k[1]:02d}-{k[2]:02d} {k[3]:02d}Z"]=c
    assert len(out)==3,len(out);return out
def cells(col,truthf):
    """col(p,z,t,q,u,v,ps,zs,u10,v10,storm)->dict. Truth on retained levels (p<ps, z>zs)."""
    C={}
    for n,c in cases().items():
        k=(c['p']<c['ps'])&(c['z']>c['zs']);s=(c['p'][k],c['z'][k],c['t'][k],c['q'][k],c['ps'],c['zs'])
        try: g=col(c['p'],c['z'],c['t'],c['q'],c['u'],c['v'],c['ps'],c['zs'],c['u10'],c['v10'],None);er=None
        except Exception as e: g={};er=repr(e)[:200]
        for q,(t,seg) in truthf(s).items():
            x=float(g.get(q,np.nan));ok=bool(np.isfinite(x) and(abs(x-t)<=1 if abs(t)<100 else abs(x-t)/abs(t)<=.01))
            C[f'{n} {q}']=dict(got=x,truth=t,segments=seg,ok=ok,err=er)
    return C
