from pathlib import Path as P
import json,zipfile,re,hashlib
L=P('06_Logs');o=L/'c38_UH_audit_20261213';a=L/'C38.2_caseD_bg';c=L/'C38.2_caseC';v=L/'voxfix_rerun_20261130_0837';s=L/'c38_repeatability_20261213';h=P('04_Handoffs');d=P('04_Decisions');ar=sorted(L.glob('caseA_r9*'));src=v/'FluidX3D/src';F=v/'decks_frozen';M=json.loads((v/'DECK_SHA.json').read_text());Z=[p for p in v.glob('**/*result*.zip') if re.search('attempt_03/|812746|batchD_attempt_08|batchA_attempt.*A_dx2|attempt_05/BG_1H',str(p))];oz=[p for t in [*a.glob('BG*_v4_*'),*a.glob('CaseD_v3_*1001')] for p in t.glob('*.zip')];cz=list(c.glob('run*/**/*.zip'))
import csv,tarfile,io,bisect
sha=lambda b:hashlib.sha256(b).hexdigest()
files={};A=h/'from_22_Lab_20261015/06_Logs_luw';B=P.cwd().parent/'38_Collaborative_Research_Lab/06_Work/C38.2';C=v/'caseC/input_00afe0f5'
def get(p):
 b=p.read_bytes();files[str(p.absolute())]=sha(b);return b
for p in [A/'prepare_caseA.py',A/'profile_caseA.dat',A/'aij_caseA_official/CaseA(1_1_2).xls',ar[1]/'prepare_stage.py',*ar[2].glob('*.json'),ar[2]/'solver.log',a/'CaseD/prepare_caseD.py',a/'prepare_BG.py',c/'prepare_caseC.py',c/'STAGING.json',v/'DECK_SHA.json',s/'INPUT_FREEZE.csv',s/'freeze_inputs.py',*d.glob('R21.4_C38.2*md'),*h.glob('C38.2*md'),*[src/i for i in ['setup.cpp','utilities.hpp','lbm.hpp']],*B.glob('data_*/AF_case[CD].csv'),B/'data_DiB2021_derived/bg_inflow.csv',*a.glob('*_v*/diagnostic_extract.py')]:
 if p.is_file():get(p)
 else:print('missing',p)
R=list(csv.DictReader((s/'INPUT_FREEZE.csv').open()));rows=[];points=[];checks=[];inv={};names=['conf.luwpf','wind_bc/profile.dat']
def check(k,p,t):
 for n in names:
  if t:
   m=next(x for x in t.getnames() if x.endswith(n));b=t.extractfile(m).read();path=str(p)+'!'+m
  else:b=get(p/n);path=str(p/n)
  checks.append([k,path,sha(b),sha(get(F/k/n)),b==get(F/k/n)])
for k,H,w in zip(['A_dx2','D','BG_1H','BG_3H','C_0D','C_1D','C_2D'],[64,100]+[20]*5,[4.491,6.65,3.1,3.1]+[3.654]*3):
 p=P(M[k]['source']);check(k,p,tarfile.open(p) if p.is_file() else None)
 if k.startswith('C_'):
  check(k,C/('case'+k),None)
  for f in c.glob('run*/payload/case'+k+'.tar.gz'):check(k,f,tarfile.open(f))
 else:
  rr=[r for r in R if r['member']==k+'/conf.luwpf'];assert len(rr)==5
  p=P(rr[0]['payload']);assert sha(get(p))==rr[0]['payload_sha256'];tar=tarfile.open(p);m='payload/'+k+'.tar.gz';check(k,str(p)+'!'+m,tarfile.open(fileobj=tar.extractfile(m)))
  for r in rr:
   b=get(P(r['deck']));assert b==get(F/k/names[0])+('vk_inlet_seed = '+r['seed']+'\n').encode() and sha(b)==r['deck_sha256'] and sha(get(s/(r['tag']+'.diff')))==r['diff_sha256']
 x,y=zip(*[map(float,l.split()) for l in get(F/k/names[1]).splitlines()[1:]])
 def u(q):
  i=bisect.bisect(x,q)-1;j=i+1;D=x[j]-x[i];t=(q-x[i])/D;g=lambda i:(y[i+1]-y[i-1])/(x[i+1]-x[i-1]);return y[i]+(3-2*t)*t*t*(y[j]-y[i])+D*t*(1-t)*((1-t)*g(i)-t*g(j))
 val=(u(H)+u(H+2))/2;zpath=next(p for p in Z if p.name.startswith(k.removeprefix('C_')+'_result'));z=zipfile.ZipFile(io.BytesIO(get(zpath)));inv[str(zpath)]=z.namelist();log=z.read('solver.log').decode(errors='ignore');gpu=re.search(r'Device Name\s*\| (.*?)\s*\|',log)[1];pt=list(csv.DictReader(z.read(next(n for n in z.namelist() if n.endswith('pointvalues.csv'))).decode().splitlines()));at=[(r['sample_x_m'],r['sample_y_m']) for r in pt if float(r['actual_agl_m'])==H];print(k,'H sites',at[:6],len(at));
 cfg=get(F/k/names[0]).decode();T,W,S=[int(re.search(i+r' = (\d+)',cfg)[1]) for i in ['run_nstep','purge_avg','purge_avg_stride']];seq=range(T-W+1,T+1,S);obs='none';oh='';oldgpu=''
 if k in ['D','BG_1H','BG_3H']:
  op=next(p for p in oz if p.name.lower().startswith(('caseD' if k=='D' else k).lower()));zz=zipfile.ZipFile(io.BytesIO(get(op)));n='profiles_upstream.json';oh=sha(zz.read(n));files[str(op.absolute())+'!'+n]=oh;lg=zz.read('solver.log').decode(errors='ignore');oldgpu=re.search(r'Device Name\s*\| (.*?)\s*\|',lg)[1];assert int(re.findall(r'Avg samples\s*\|\s*(\d+)',lg)[-1])==len(seq)
  for r in json.loads(zz.read(n)):
   if r['height_agl_m']==H:
    points.append(dict(case=k,**r,first=seq[0],last=seq[-1],end=T,stride=S,N=len(seq),archive=str(op),member_sha256=oh));
    if r['x_m']==2 and r['y_m'] in [110,330,550]:obs=(r['y_m'],r['speed_mps'],r['u_mps'])
 row=[k,H,u(H),u(H+1),u(H+2),val,w,100*(val/w-1),obs,seq[0],seq[-1],T,S,len(seq),gpu,oldgpu];print(row);rows.append(row+[str(zpath),sha(get(zpath)),sha(get(F/k/names[0])),sha(get(F/k/names[1])),oh]);
for p in cz:inv[str(p)]=zipfile.ZipFile(io.BytesIO(get(p))).namelist()
print('checks',len(checks),[r[1] for r in checks if not r[-1]],len(points));print([p.split('/')[-1] for p in files if '38_Collab' in p]);
