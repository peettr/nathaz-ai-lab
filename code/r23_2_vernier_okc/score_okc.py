"""Frozen scoring: pair exact forecast keys to nearest valid METAR within ±30 min.

Forecast CSV columns: station,init,lead,hrrr[,det,prob]; speeds in m/s.
METAR CSV columns: station,valid,sknt; UTC, no gust fields. Explicitly split
on target valid time; block resampling is UTC initialization date.
"""
import argparse
from pathlib import Path
import numpy as np
import pandas as pd

TRAIN=('2025-01-01','2026-01-01'); TEST=('2026-01-01','2026-10-01')
STATIONS=set('CHK CQB GOK HSD OKC OUN PWA RCE RQO SNL SRE TIK'.split()); MODELS=['hrrr','mos','det','prob']
EDGES=[-np.inf,.5,3.4,5.5,8,10.8,13.4,np.inf]
LABELS=['<0.5','0.5–3.4','3.4–5.5','5.5–8.0','8.0–10.8','10.8–13.4','≥13.4']

def load_forecast(path, window, cols, leads):
    f=pd.read_csv(path); assert set(f.station.unique())==STATIONS
    f['init']=pd.to_datetime(f.init,utc=True,format='mixed'); assert (f.init.dt.hour==12).all() and (f.init==f.init.dt.floor('h')).all()
    assert set(f.lead.unique())==set(leads)
    assert not f.duplicated(['station','init','lead']).any()
    f['valid']=f.init+pd.to_timedelta(f.lead,unit='h')
    f=f[(f.valid>=pd.Timestamp(window[0],tz='UTC'))&(f.valid<pd.Timestamp(window[1],tz='UTC'))].copy()
    for c in cols:
        f[c]=pd.to_numeric(f[c],errors='coerce'); f.loc[(f[c]<0)|~np.isfinite(f[c]),c]=np.nan
    return f

def load_obs(path,window):
    o=pd.read_csv(path,comment='#',usecols=['station','valid','sknt']); o['obs_time']=pd.to_datetime(o.valid,utc=True,format='mixed',errors='coerce'); o['obs']=pd.to_numeric(o.sknt,errors='coerce')*(1852/3600)
    o=o[o.station.isin(STATIONS)&np.isfinite(o.obs)&(o.obs>=0)&(o.obs_time>=pd.Timestamp(window[0],tz='UTC'))&(o.obs_time<pd.Timestamp(window[1],tz='UTC'))]; o=o[['station','obs_time','obs']].drop_duplicates(); conflict=o.duplicated(['station','obs_time'],keep=False)
    return o[~conflict].sort_values('obs_time')

def pair(f,o):
    # merge_asof nearest: pandas chooses earlier when exactly equidistant.
    x=pd.merge_asof(f.sort_values('valid'),o,left_on='valid',right_on='obs_time',by='station',direction='nearest',tolerance=pd.Timedelta('30min'))
    x['tod']=x.valid.dt.hour//6; return x

def main():
    a=argparse.ArgumentParser(); a.add_argument('forecast_train'); a.add_argument('obs_train'); a.add_argument('forecast_test'); a.add_argument('obs_test'); a.add_argument('out'); a.add_argument('--reduced',action='store_true'); g=a.parse_args()
    dest=Path(g.out); dest.mkdir(parents=True,exist_ok=False); leads=[6,12,24,48] if g.reduced else list(range(3,49,3))
    fit=pair(load_forecast(g.forecast_train,TRAIN,['hrrr'],list(range(3,49,3))),load_obs(g.obs_train,TRAIN)).dropna(subset=['obs','hrrr'])
    coeff=[]
    for (station,tod), f in fit.groupby(['station','tod']):
        x=np.column_stack([np.ones(len(f)),f.hrrr]); b,_,rank,_=np.linalg.lstsq(x,f.obs,rcond=None); assert rank==2,(station,tod)
        coeff.append(dict(station=station,tod=tod,intercept=b[0],slope=b[1],n=len(f)))
    coef=pd.DataFrame(coeff); assert len(coef)==4*len(STATIONS); coef.to_csv(dest/'mos_coeff.csv',index=False)
    f=pair(load_forecast(g.forecast_test,TEST,['hrrr','det','prob'],leads),load_obs(g.obs_test,TEST)); f=f.merge(coef.drop(columns='n'),on=['station','tod'],validate='many_to_one'); f['mos']=f.intercept+f.slope*f.hrrr
    f['available']=f[['obs']+MODELS].notna().all(axis=1); f.to_csv(dest/'paired.csv.gz',index=False)
    d=f[f.available].copy(); assert len(d) and set(d.station)==STATIONS
    d['bin']=np.searchsorted(EDGES,d.obs,side='right')-1; days=pd.Index(sorted(d.init.dt.normalize().unique())); nd=len(days); assert nd>=2
    d['day']=days.get_indexer(d.init.dt.normalize()); rng=np.random.default_rng(385320); draws=rng.multinomial(nd,np.full(nd,1/nd),size=1000)
    c=d.assign(**{m+'_bias':d[m]-d.obs for m in MODELS},**{m+'_mae':abs(d[m]-d.obs) for m in MODELS}); metrics=[m+'_'+k for m in MODELS for k in ['bias','mae']]
    for m in ['det','prob']:
        for b in ['hrrr','mos']:
            k=m+'-minus-'+b+'_mae'; c[k]=c[m+'_mae']-c[b+'_mae']; metrics.append(k)
    records=[]
    for bn in [-1,*range(7)]:
        s=c if bn==-1 else c[c.bin==bn]; n=len(s); idx=s.day.to_numpy(); count=np.bincount(idx,minlength=nd); denom=draws@count; nonzero=denom>0
        for k in metrics:
            num=np.bincount(idx,s[k].to_numpy(),minlength=nd); vals=(draws[nonzero]@num)/denom[nonzero]; lo,hi=np.quantile(vals,[.025,.975]) if len(vals) else (np.nan,np.nan)
            records.append(dict(bin='全样本' if bn==-1 else LABELS[bn],n=n,days=int((count>0).sum()),metric=k,value=s[k].mean(),lo=lo,hi=hi,boot_valid=int(nonzero.sum())))
    out=pd.DataFrame(records); out[out.bin=='全样本'].to_csv(dest/'overall.csv',index=False); out[out.bin!='全样本'].to_csv(dest/'bins.csv',index=False)
    def verdict(m):
        t=out[(out.metric==m+'_bias')&out.bin.isin(LABELS[4:6])]; assert len(t)==2
        if (t.n<100).any(): return '不判'
        if (t.hi<0).all() and (t.value<=-2).all(): return '成立'
        if ((t.lo<=0)&(t.hi>=0)).any() or (t.value>-1).any(): return '不成立'
        return '部分成立'
    text=['# Vernier OKC 12 站 · 脚本生成评分','',f'12 UTC；时效 {leads}；共同配对 {len(d):,}/{len(f):,} 行，{nd} 个起报日；单位 m/s。','', '## ② 配对 MAE', '| 方法 | N | MAE | 95% 区间 |','|---|---:|---:|---|']
    for r in out[(out.bin=='全样本')&out.metric.isin([m+'_mae' for m in MODELS])].itertuples(): text.append(f'| {r.metric} | {r.n} | {r.value:.4f} | [{r.lo:.4f}, {r.hi:.4f}] |')
    text.extend(['','## ③ 分档偏差、MAE 与两强风档配对 MAE 差',f'判定词：Vernier-Det **{verdict("det")}**；Vernier-Prob（单检查点） **{verdict("prob")}**。','| 档位 | 方法·指标 | N | 点值 | 95% 区间 |','|---|---|---:|---:|---|'])
    for r in out[out.bin!='全样本'].itertuples():
        if '-minus-' in r.metric and r.bin not in LABELS[4:6]: continue
        text.append(f'| {r.bin} | {r.metric} | {r.n} | {r.value:.4f} | [{r.lo:.4f}, {r.hi:.4f}] |')
    text.extend(['','## ④ 范围','只评 OKC 12 站的名义 10 m 风速；逐站风速计高度未独立核验；不评 100 m 以上或连续场。'])
    (dest/'score_report.md').write_text('\n'.join(text)+'\n')

if __name__=='__main__': main()
