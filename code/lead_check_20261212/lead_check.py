# 事后核对（Lead，看过结果之后写）：独立复算冻结结果 + 描述性补充，不改判定
import pandas as pd, numpy as np
d=pd.read_csv('../cpu2134s_receipt/paired.csv.gz'); print('cols',list(d.columns),len(d))
d=d[d[['obs','hrrr','mos','det']].notna().all(axis=1)].copy()
d['day']=pd.to_datetime(d.init,utc=True).dt.normalize().dt.strftime('%Y%m%d')
M=['hrrr','mos','det']; rng=np.random.default_rng(1)
def ci(s,v):
    g=v.groupby(s.day).agg(['sum','count']).to_numpy(); n=len(g); i=rng.integers(0,n,(2000,n))
    b=g[i,0].sum(1)/g[i,1].sum(1); return f"{v.mean():+.3f} [{np.quantile(b,.025):+.3f},{np.quantile(b,.975):+.3f}]"
def ae(s,m): return (s[m]-s.obs).abs()
print('N',len(d),'MAE',{m:round(ae(d,m).mean(),4) for m in M})
print('全样本 det-hrrr',ci(d,ae(d,'det')-ae(d,'hrrr')),' det-mos',ci(d,ae(d,'det')-ae(d,'mos')))
for L,s in d.groupby('lead'): print('lead',L,len(s),{m:round(ae(s,m).mean(),3) for m in M},'det-hrrr',ci(s,ae(s,'det')-ae(s,'hrrr')),'det-mos',ci(s,ae(s,'det')-ae(s,'mos')))
print('sigmaF/sigmaO',{m:round(d[m].std()/d.obs.std(),3) for m in M},'整体偏差',{m:round((d[m]-d.obs).mean(),3) for m in M})
print('按观测分档 bias'); 
for a,b in [(8,10.8),(10.8,13.4),(8,99)]:
    s=d[(d.obs>=a)&(d.obs<b)]; print(a,b,len(s),s.day.nunique(),{m:ci(s,s[m]-s.obs) for m in M})
print('按各自预报值分档 bias')
for a,b in [(5.5,8),(8,10.8),(10.8,13.4)]:
    for m in M:
        s=d[(d[m]>=a)&(d[m]<b)]; print(a,b,m,len(s),s.day.nunique(), ci(s,s[m]-s.obs) if len(s)>20 else 'few')
print('站点'); t=pd.DataFrame({m:ae(d,m).groupby(d.station).mean() for m in M}); t['n']=d.groupby('station').size(); print(t.round(3)); print('det<mos 站数',(t.det<t.mos).sum(),'det<hrrr',(t.det<t.hrrr).sum())
print('>=13.4'); print(d[d.obs>=13.4][['station','init','lead','obs','hrrr','mos','det']].round(2).to_string())
s=d[~((d.station=='OUN')&(d.obs>20))]; print('去 OUN>20 后 MAE',{m:round(ae(s,m).mean(),4) for m in M})
