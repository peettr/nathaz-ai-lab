#!/usr/bin/env python3
"""R50.1 frozen-v1.4 look2 reader with the 12-07 Lead rulings."""
import ast
import argparse
from hashlib import sha256
import json
from itertools import combinations
from pathlib import Path, PurePosixPath
import re
import tarfile, tempfile
import numpy as np
from scipy.stats import norm, t

ROOT=Path(__file__).resolve().parent
METRICS=('CLrms','CD','St','Cp_rms','tau_SL')
PAIRS={('A1','A0'),('A3','A0'),('A2','B0'),('A4','B0'),('B0','A0'),('A2','A1'),('A4','A3'),('C2','C1')}
FREEZE='criteria_v1_4_FROZEN_补登_reader_look2_20261213.sha256'
DT=.01


def load_plan():
    # Reuse the exact frozen expressions/functions without executing its file-writing top level.
    path=ROOT.parent/'plan_v1_4.py'
    data=path.read_bytes()
    frozen=(ROOT.parent/'criteria_v1_4_FROZEN_20261204.sha256').read_text()
    expected=next(l.split()[0] for l in frozen.splitlines() if l.split()[-1].endswith('/plan_v1_4.py'))
    if sha256(data).hexdigest()!=expected: raise ValueError('planning source hash mismatch')
    tree=ast.parse(data)
    names={'M','LOOKS','E'}
    selected=[n for n in tree.body if (isinstance(n,ast.FunctionDef) and n.name=='welch') or (isinstance(n,ast.Assign) and len(n.targets)==1 and isinstance(n.targets[0],ast.Name) and n.targets[0].id in names)]
    critical_expr=next(n.value for n in ast.walk(tree) if isinstance(n,ast.Assign) and ast.unparse(n)=='c = float(t.ppf(1 - a / (2 * M), nuw))')
    env={'t':t,'norm':norm}
    exec(compile(ast.Module(body=selected,type_ignores=[]),str(path),'exec'),env)
    env['critical_expr']=compile(ast.Expression(critical_expr),str(path),'eval')
    return env


def critical(plan,nu):
    return eval(plan['critical_expr'],plan,{'a':plan['LOOKS']['look2_T150_fixed'][0],'nuw':nu})


def verdict(metric,d,s,c,a,b,e,unstable):
    if unstable or not s: return '0'
    significant=abs(d)>=c*s
    signs=(a>0 and b>0 and d>0) or (a<0 and b<0 and d<0)
    if metric=='tau_SL' and e is None:
        return ('1b' if signs else '4') if significant else '5'
    inside=abs(d)+c*s<=e
    if significant and signs:
        if abs(d)-c*s>e: return '1a'
        if inside: return '5' if metric=='St' else '2'
        return '1b'
    if not significant and inside and metric!='St': return '3'
    if significant and not signs: return '4'
    return '5'


def look1_label(code):
    return code if code in ('1a','1b') else '待二读'


def resolve_code(prior,code):
    return prior if prior in ('1a','1b') else code


def prior_codes(manifest):
    entry=manifest['look1']; path=Path(entry['path']).resolve(strict=True)
    if manifest['kind']=='synthetic-fixture' and not path.is_relative_to(Path(tempfile.gettempdir()).resolve()):
        raise ValueError('fixture must be in scratch')
    data=path.read_bytes()
    if sha256(data).hexdigest()!=entry['sha256']: raise ValueError('look1 hash mismatch')
    doc=json.loads(data)
    if doc['kind']!=manifest['kind'] or doc['comparison']!=manifest['run']+'-'+manifest['ref']:
        raise ValueError('wrong look1 report')
    out={}
    for key in METRICS:
        row=doc['metrics'][key]; code=row['raw_code']
        if code not in ('0','1a','1b','2','3','4','5') or row['look1']!=look1_label(code) or 'look2' in row:
            raise ValueError('invalid look1 decision')
        out[key]=row['look1']
    return out


def block_se(values):
    return float(np.std(values,ddof=1)/np.sqrt(len(values))) if len(values)>=2 else None


def slope(sds):
    if len(sds)!=3 or any(v is None or not np.isfinite(v) or v<=0 for v in sds): return None
    return float(np.polyfit(np.log([2.5,5,10]),np.log(sds),1)[0])


def strict_rows(tf,member,width):
    if member.size>200_000_000 or not member.isfile(): raise ValueError('invalid series member')
    with tf.extractfile(member) as fp:
        result=[]; headers=[]
        for line in fp:
            line=line.strip()
            if not line: continue
            if line.startswith(b'#'):
                headers.append(line[1:].decode('ascii').split()); continue
            cols=line.replace(b'(',b' ').replace(b')',b' ').split()
            if width and len(cols)!=width: raise ValueError(f'{member.name}: expected {width} columns')
            result.append(list(map(float,cols)))
    a=np.asarray(result)
    if a.ndim!=2 or len(a)<2 or not np.isfinite(a).all() or np.any(np.diff(a[:,0])<=0): raise ValueError(f'bad series {member.name}')
    return a,headers


def load_replica(path,expected,synthetic):
    path=Path(path).resolve(strict=True)
    if synthetic and not path.is_relative_to(Path(tempfile.gettempdir()).resolve()): raise ValueError('synthetic fixture must be in scratch')
    with path.open('rb') as fp:
        digest=sha256()
        for chunk in iter(lambda: fp.read(1024*1024), b''): digest.update(chunk)
        if digest.hexdigest()!=expected: raise ValueError('archive hash mismatch')
        fp.seek(0)
        with tarfile.open(fileobj=fp,mode='r:') as tf:
            found={}
            for member in tf:
                parts=PurePosixPath(member.name).parts
                if len(parts)!=4 or parts[0]!='postProcessing': continue
                obj,_,name=parts[1:]
                keys={('forceCoeffs1','coefficient.dat'):'force',('sideCpV12a','p'):'p',('shearU','U'):'u'}
                key=keys.get((obj,name))
                if not key: continue
                if key in found: raise ValueError(f'ambiguous member for {key}')
                a,headers=strict_rows(tf,member,{'force':None,'p':161,'u':601}[key])
                if key=='force':
                    h=[x for x in headers if x[:1]==['Time'] and {'Cd','Cl'}<=set(x)]
                    if len(h)!=1 or len(h[0])!=a.shape[1]: raise ValueError('invalid Cd/Cl header')
                    a=a[:,[0,h[0].index('Cl'),h[0].index('Cd')]]
                found[key]=a
    if set(found)!={'force','p','u'}: raise ValueError('missing required series')
    return found


def weighted_rows(a,lo,hi):
    # Clip physical sample support [ti, ti+1) to this window.
    times=a[:,0]
    right=np.r_[times[1:],hi]
    w=np.minimum(right,hi)-np.maximum(times,lo)
    keep=w>0
    if not keep.any(): raise ValueError('no time support in window')
    return w[keep],a[keep,1:]


def time_grid(lo,hi,series):
    x=lo+DT*np.arange(int(np.floor((hi-lo)/DT+1e-9))+1)
    left=max(v[0,0] for v in series)
    right=min(v[-1,0] for v in series)
    return x[(x>=left-1e-10)&(x<=min(hi,right)+1e-10)]


def intervals(a,lo,hi):
    x=time_grid(lo,hi,[a]); y=np.interp(x,a[:,0],a[:,1])
    if len(y)<3 or not np.ptp(y): return np.empty((0,2))
    y-=y.mean()
    f=np.fft.rfftfreq(len(x),DT); hann=np.abs(np.fft.rfft(y*np.hanning(len(y)))); pk=int(np.argmax(hann[1:])+1)
    if hann[pk]<=0: return np.empty((0,2))
    spec=np.fft.rfft(y); spec[f>2*f[pk]]=0
    y=np.fft.irfft(spec,n=len(x)); i=np.flatnonzero((y[:-1]<=0)&(y[1:]>0))
    crossings=x[i]-DT*y[i]/(y[i+1]-y[i])
    return np.column_stack((crossings[:-1],np.diff(crossings)))


def periods_in(periods,lo,hi):
    i,j=np.searchsorted(periods[:,0],[lo,hi])
    return periods[i:j,1]


def moments(a,w):
    return np.average(a,axis=0,weights=w),np.average(a*a,axis=0,weights=w)


def metrics(reps,lo,hi):
    force=[]; pressure=[]; vel=[]; st=[]
    for rep in reps:
        fw,f=weighted_rows(rep['force'],lo,hi)
        pw,p=weighted_rows(rep['p'],lo,hi)
        uw,u=weighted_rows(rep['u'],lo,hi)
        force.append((fw.sum(),*moments(f,fw)))
        pressure.append((pw.sum(),*moments(p,pw)))
        uv=u.reshape(-1,200,3); v=uv[:,:,0]; w=uv[:,:,1]
        vel.append((uw.sum(),np.average(np.stack((v,w,v*w),axis=1),axis=0,weights=uw)))
        st.append(periods_in(rep['periods'],lo,hi))
    def pooled(rows,i): return sum(n*rest[i] for n,*rest in rows)/sum(row[0] for row in rows)
    fmean=pooled(force,0); frms=np.sqrt(max(0.,pooled(force,1)[0]-fmean[0]**2))
    cp=np.sqrt(np.maximum(0,pooled(pressure,1)-pooled(pressure,0)**2)).mean()*2 # magUInf=1
    um,vm,uvm=pooled(vel,0); cov=(uvm-um*vm).reshape(2,2,2,25).mean(axis=2)
    shear=(cov*np.array([-1,1])[None,:,None]).max(axis=2).mean()
    n=sum(map(len,st)); return dict(zip(METRICS,map(lambda x: None if x is None else float(x),(frms,fmean[1],n/sum(map(np.sum,st)) if n else None,cp,shear))))


def independence(reps,start,nc,f):
    x=time_grid(start,start+nc/f,[rep['force'] for rep in reps]); pairs=[]
    sig=[np.interp(x,rep['force'][:,0],rep['force'][:,1]) for rep in reps]
    maxlag=int(np.floor(1/f/DT+1e-9))
    for (i,a),(j,b) in combinations(enumerate(sig,1),2):
        best=None
        if len(x)>=2 and np.ptp(a)>0 and np.ptp(b)>0:
            for lag in range(-maxlag,maxlag+1):
                offset=abs(lag); n=len(x)-offset
                if (n-1)*DT < 1/f-1e-10: best=None; break
                u,v=(a[:n],b[offset:]) if lag>=0 else (a[offset:],b[:n])
                if not np.ptp(u) or not np.ptp(v): best=None; break
                u=u-u.mean(); v=v-v.mean()
                denom=np.sqrt(np.sum(u*u)*np.sum(v*v))
                if not denom: best=None; break
                rho=abs(float(np.sum(u*v)/denom))
                best=max(best or 0.,min(rho,1.))
        pairs.append({'replicas':[i,j],'rho_max':best})
    top=max((p['rho_max'] for p in pairs if p['rho_max'] is not None),default=None)
    threshold=float(2/np.sqrt(nc)); undefined=any(p['rho_max'] is None for p in pairs)
    return {'rho_max':None if undefined else top,'threshold':threshold,'pairs':pairs,'fallback_r1':undefined or (top is not None and top>threshold),'undefined':undefined,'grid_dt':DT}


def block_sd(values):
    valid=[v for v in values if v is not None]
    if len(valid)<2: return None
    return float(np.std(valid,ddof=1)) if np.ptp(valid) else 0.


def join_series(parts):
    # Only chronological segments of ONE replica. At an identical boundary use the restart sample.
    chunks=[]
    for a in parts:
        if chunks:
            gap=a[0,0]-chunks[-1][-1,0]
            if gap<0 or gap>.041000001: raise ValueError('segment overlap or gap: audit splice before reading')
            if gap==0: chunks[-1]=chunks[-1][:-1]
        chunks.append(a)
    if not chunks: raise ValueError('empty replica')
    return np.concatenate(chunks)


def full_window(entry,synthetic):
    parts=[load_replica(e['path'],e['sha256'],synthetic) for e in entry.get('segments',[entry])]
    return {key:join_series([p[key] for p in parts]) for key in ('force','p','u')}


def arm(name,cfg,synthetic):
    st=float(cfg['st_ref']); start=float(cfg['start']); nc=50 if name in ('A0','B0') else 75
    if not np.isfinite(st) or st<=0 or not np.isfinite(start): raise ValueError('invalid time config')
    entries=sorted(cfg['replicas'],key=lambda x:x['r'])
    if [r['r'] for r in entries]!=list(range(1,150//nc+1)): raise ValueError('missing or duplicate replica')
    reps=[full_window(r,synthetic) for r in entries]; end=start+nc/st
    for rep in reps:
        for k,v in rep.items():
            if v[0,0]>start+.041 or v[-1,0]<end-.041: raise ValueError(f'window not covered: {k}')
    diag=independence(reps,start,nc,st)
    for rep in reps: rep['periods']=intervals(rep['force'],start,end)
    pooled=metrics(reps,start,end)
    if diag['fallback_r1']: reps=reps[:1]
    mid=(start+end)/2
    windows=[metrics(reps,lo,hi) for lo,hi in ((start,end),(start,mid),(mid,end))]
    blocks={}
    for size in (2.5,5,10):
        blocks[size]=[metrics([rep],start+i*size/st,start+(i+1)*size/st) for rep in reps for i in range(int(nc//size))]
    out={}
    for m in METRICS:
        bm=[[row[m] for row in blocks[size] if row[m] is not None] for size in (2.5,5,10)]
        sd=[block_sd(v) for v in bm]; sl=slope(sd)
        k=len(bm[1]); se=block_se(bm[1]); zero_st=m=='St' and any(v==0 for v in sd)
        out[m]={'values':[w[m] for w in windows],'s':se,'k':k,'slope':sl,'block_sd':sd,'valid_blocks':list(map(len,bm)),'zero_st':zero_st,'unstable':sl is None or sl>=0 or (diag['fallback_r1'] and k<3)}
    return out,diag,pooled


def verify_freeze():
    manifest=ROOT.parent/FREEZE
    if not manifest.is_file(): raise ValueError('PRODUCTION HOLD: reader freeze manifest is absent')
    verified=set()
    base=ROOT.parent.parent
    for line in manifest.read_text().splitlines():
        h,name=line.split(maxsplit=1); p=(base/name).resolve(strict=True)
        if not p.is_relative_to(ROOT.parent) or p.suffix=='.tar': raise ValueError('invalid freeze entry')
        if sha256(p.read_bytes()).hexdigest()!=h: raise ValueError('reader freeze hash mismatch: '+name)
        verified.add(p)
    required={Path(__file__).resolve(),ROOT/'裁定_四项口径_Lead_20261207.md'}
    if not required<=verified: raise ValueError('reader or Lead ruling missing from freeze')


def compare(manifest,allow_production=False):
    synthetic=manifest.get('kind')=='synthetic-fixture'
    if not synthetic:
        if manifest.get('kind')!='production' or not allow_production: raise ValueError('PRODUCTION HOLD: explicit --production required')
        verify_freeze()
    run,ref=pair=(manifest['run'],manifest['ref'])
    if pair not in PAIRS: raise ValueError('unregistered comparison direction')
    prior=prior_codes(manifest)
    plan=load_plan()
    a,arho,all_a=arm(run,manifest['arms'][run],synthetic); b,brho,all_b=arm(ref,manifest['arms'][ref],synthetic)
    rows={}
    for m in METRICS:
        aa,bb=a[m],b[m]; ds=[x-y if x is not None and y is not None else None for x,y in zip(aa['values'],bb['values'])]; d,front,back=ds
        s1,s2=aa['s'],bb['s']; factor=1.8 if m=='St' else 1.; tau_ref=bb['values'][0] if m=='tau_SL' else None
        e=(.1*tau_ref if tau_ref is not None and tau_ref>0 else None) if m=='tau_SL' else .05 if m=='Cp_rms' else plan['E'][m]
        sigma,nu,c=None,None,None
        if aa['zero_st'] or bb['zero_st']: sigma=0.
        elif s1 is not None and s2 is not None:
            if m=='tau_SL': s2*=1.1
            if s1 or s2:
                sigma,nu=plan['welch'](factor*s1,aa['k'],factor*s2,bb['k']); c=critical(plan,nu)
            else: sigma=0.
        unstable=aa['unstable'] or bb['unstable'] or any(x is None for x in ds)
        code=verdict(m,d,sigma,c,front,back,e,unstable)
        rows[m]={'run':aa['values'][0],'ref':bb['values'][0],'D':d,'D_front':front,'D_back':back,'sigma_D':sigma,'nu':nu,'c':c,'E':e,'note':'参照值非正，等效界不可用' if m=='tau_SL' and tau_ref is not None and tau_ref<=0 else None,'k':[aa['k'],bb['k']],'slopes':[aa['slope'],bb['slope']],'block_sd':[aa['block_sd'],bb['block_sd']],'valid_blocks':[aa['valid_blocks'],bb['valid_blocks']],'raw_code':code,'look1':prior[m],'look2':code,'final':resolve_code(prior[m],code)}
        x,y=all_a[m],all_b[m]
        rows[m]['all_replicas']={'label':'事后、非确认、不进判词','run':x,'ref':y,'D':None if x is None or y is None else x-y}
    return {'look1_sha256':manifest['look1']['sha256'],'T2':150,'alpha2':plan['LOOKS']['look2_T150_fixed'][0],'nominal_k':30,'block_note':'10周期仅取每副本完整块，75周期尾5仅从该稳定性估计中舍弃。','kind':manifest['kind'],'comparison':run+'-'+ref,'independence':{run:arho,ref:brho},'metrics':rows}


def main():
    cli=argparse.ArgumentParser(description=__doc__); cli.add_argument('manifest',type=Path); cli.add_argument('output',type=Path); cli.add_argument('--production',action='store_true'); args=cli.parse_args()
    conf=json.loads(args.manifest.read_text())
    p=args.output.resolve(); pjson,pmd=p.with_suffix('.json'),p.with_suffix('.md')
    synthetic=conf.get('kind')=='synthetic-fixture'
    if (synthetic and not p.is_relative_to(Path(tempfile.gettempdir()).resolve())) or not p.parent.is_dir() or pjson.exists() or pmd.exists(): raise ValueError('new output path required')
    report=compare(conf,allow_production=args.production)
    with pjson.open('x') as fp: json.dump(report,fp,ensure_ascii=False,indent=2,allow_nan=False)
    def fmt(x): return '—' if x is None else f'{x:.7g}' if isinstance(x,float) else str(x)
    with pmd.open('x') as fp:
        usage='合成自检' if synthetic else '生产二读'
        print(f"# {report['comparison']}（{usage}）\n",file=fp)
        for n,x in report['independence'].items(): print(f"{n}: ρmax={fmt(x['rho_max'])}；阈值={fmt(x['threshold'])}；退回 r1={x['fallback_r1']}  ",file=fp)
        print('\n|项|D|σ_D|ν|c|前半|后半|斜率(运行/参照)|一读|T₂|终判|全副本合并 D（事后、非确认、不进判词）|\n|---|---|---|---|---|---|---|---|---|---|---|---|',file=fp)
        for n,x in report['metrics'].items(): print('|'+ '|'.join([n]+[fmt(x[k]) for k in ('D','sigma_D','nu','c','D_front','D_back')]+[' / '.join(map(fmt,x['slopes'])),x['look1'],x['look2'],x['final'],fmt(x['all_replicas']['D'])])+'|',file=fp)
        print('\n'+report['block_note'],file=fp)
        if report['metrics']['tau_SL']['note']: print('\nτ_SL：'+report['metrics']['tau_SL']['note'],file=fp)
        print('\n峰值及标准差的块均值标准误代表性未验证；St 的 ×1.8 尚未在 W2 验证。',file=fp)

if __name__=='__main__': main()

