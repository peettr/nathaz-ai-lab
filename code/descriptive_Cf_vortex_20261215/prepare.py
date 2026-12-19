import re,tarfile,json,hashlib,csv,shutil,gzip
from pathlib import Path as P
import numpy as np
import matplotlib.pyplot as plt
out=P('out');out.mkdir()
cfg=json.loads(P('config.json').read_text()); assert set(cfg)==set('C1 C2 A1 A2 A3 A4'.split())
meshes={'W2c':'d1f488fbd09cb5afd7305a60eb5025d8d9ec0c96f4ac353e3ed281a678fa3ffe','W2-20':'f743c7180dbd137506ab9af6508b3ffa02ff62742e5c067ef779cea826b261a2','W2-10':'22e5b0d8f0474c06e2d75eac28ebf0ad960b5428300d289937ef0db68559f74d'}
cs=iter('bb7361001a558e394d42506d0c069b3acdba18afd32d0f918b33dd180d8a1eca 5aa3e6cb541f5296031312b49d180632b20d9df88f2406b2c8cd13c9f94a4fc2 6a583b197055b229bd28586a41650b0d59c9ac7c13c97a510dea0fc68203a63c 7cafae0043add35d376f7dfb002ea1abd19860d95a87843f675d041468d7f58a'.split())
def checked(path,h):
 with open(path,'rb') as f: assert hashlib.file_digest(f,'sha256').hexdigest()==h,path
 print('SHA OK',path,h,flush=True);return tarfile.open(path)
def copy(t,m,d):
 assert m.isfile() and m.size>0 and '..' not in P(m.name).parts and not P(m.name).is_absolute()
 p=d/m.name;p.parent.mkdir(exist_ok=True,parents=True)
 with p.open('xb') as f: shutil.copyfileobj(t.extractfile(m),f)
def probe(t,field,xy):
 m,=[m for m in t if re.search('/midCpCf/[^/]+/'+field+r'(?:\.gz)?$',m.name)]
 f=t.extractfile(m);f=gzip.GzipFile(fileobj=f) if m.name.endswith('.gz') else f
 coords=[];data=[]
 for b in f:
  if b.startswith(b'#'):
   q=re.match(rb'#\s*Probe\s+(\d+)\s+\(([^)]+)\)',b)
   if q:
    assert int(q[1])==len(coords);coords.append(np.fromstring(q[2].decode(),sep=' '))
  elif b.strip(): data.append(np.fromstring(b.translate(None,b'()').decode(),sep=' '))
 a=np.stack(data);assert np.allclose(coords,np.c_[xy,np.full(160,2.)],atol=1e-6) and np.isfinite(a).all() and np.abs(a[:,1:]).max()<1e10
 assert a.shape[1]==(161 if field=='p' else 481);return a

def coord(x,y):
 if x==-.5:return y%4,0,1
 if y==.5:return 1+x,1,0
 if x==.5:return 2-y,0,-1
 assert y==-.5;return 3-x,-1,0
for grid,pair in zip(meshes,[('C1','C2'),('A1','A2'),('A3','A4')]):
 fig,axes=plt.subplots(3,1,sharex=True,figsize=(12,8));rows=[]
 for arm,color,model in zip(pair,['#1767ae','#e87713'],[r'$\Delta_{max}$',r'$\Delta_R$']):
  d=cfg[arm];xy=np.array(d['xy'],float);s,tx,ty=np.array([coord(*z) for z in xy]).T;ix=s.argsort();assert len(set(s))==160
  for r in sorted(d['replicas'],key=lambda x:x['r']):
   i=r['r'];sha=next(cs) if arm.startswith('C') else r['sha256']
   with checked(r['path'],sha) as t:
    pp=probe(t,'p',xy);ww=probe(t,'wallShearStress',xy);ts=pp[:,0];assert np.array_equal(ts,ww[:,0]);dt=np.diff(ts);assert dt.min()>0 and dt.max()<.061
    us=[m for m in t if re.fullmatch(r'(?:\./)?processor\d+/[\d.eE+-]+/U(?:\.gz)?',m.name)];end,={P(m.name).parts[-2] for m in us};assert len(us)==48 and {P(m.name).parts[-3] for m in us}=={f'processor{k}' for k in range(48)}
    hi=float(end);lo=hi-30/d['st_ref'];assert abs(ts[0]-lo)<.061 and abs(hi-ts[-1])<.061
    if i==1:
     root=P(arm);root.mkdir();(root/'system').mkdir();(root/'case.foam').touch();(root/'time.txt').write_text(end)
     for m in us:copy(t,m,root)
    print(arm,i,len(ts),ts[0],ts[-1],end,flush=True)
    w=np.diff(np.r_[lo,(ts[1:]+ts[:-1])/2,hi]);assert w.min()>0;w/=w.sum()
    cf=2*(tx*ww[:,1::3]+ty*ww[:,2::3]);cp=2*pp[:,1:];v=[]
    for a in (cf,cp):
     mu=w@a;v.extend([mu,np.sqrt(w@((a-mu)**2))])
    for k in ix:rows.append([grid,arm,i,k,*xy[k],2,s[k],tx[k],ty[k],1,*[a[k] for a in v],len(ts),ts[0],ts[-1],end,sha])
    for ax,z in zip(axes,v):
     for j,ids in enumerate(np.split(ix,np.searchsorted(s[ix],[.5,1.5,2.5,3.5]))):ax.plot(s[ids],z[ids],'-' if i==1 else '--',color=color,lw=1.45,label=f'{model}  r{i}' if not j else None)
 assert len(rows)==640
 with (out/f'{grid}_wall.csv').open('x') as f:
  wr=csv.writer(f);wr.writerow('grid arm replica probe x y z s_D tx ty Uinf Cf_mean Cf_rms Cp_mean Cp_rms N first last end read1_sha256'.split());wr.writerows(rows)
 for ax,y in zip(axes,['Mean Cf','RMS Cf (fluctuation)','Mean Cp (gauge)']):
  ax.set(xlim=(0,4),ylabel=y);ax.grid(axis='y',alpha=.2);ax.spines[['top','right']].set_visible(False)
  for x in [.5,1.5,2.5,3.5]:ax.axvline(x,c='0.65',lw=.8)
 for x,name in zip([.25,1,2,3,3.75],['Front','Top','Rear','Bottom','Front']):axes[0].text(x,1.035,name,transform=axes[0].get_xaxis_transform(),ha='center')
 axes[-1].set_xlabel('s/D   |   clockwise from front centre (+y first)');fig.suptitle(f'{grid}   /   30 reference cycles per replica   /   R50.1 read1 · midCpCf',y=.98);fig.legend(*axes[0].get_legend_handles_labels(),loc='upper center',bbox_to_anchor=(.5,.946),ncol=4,frameon=False);fig.subplots_adjust(top=.835,hspace=.17);fig.savefig(out/f'{grid}_wall.png',dpi=180);plt.close(fig)
for grid,pair in zip(meshes,[('C1','C2'),('A1','A2'),('A3','A4')]):
 with checked(f'/groups/kareem/[用户]/R50_1_w2_prec_20261202/{grid}/checkpoint40.tar',meshes[grid]) as t:
  for m in t:
   if m.isfile() and re.fullmatch(r'(?:\./)?(?:processor\d+/)?constant/polyMesh/[^/]+',m.name):
    for arm in pair:copy(t,m,P(arm))
 for arm in pair:
  root=P(arm);end=(root/'time.txt').read_text();prec=next((n for n in range(12,18) if format(float(end),f'.{n}g')==end),17)
  for k in ['']+[f'processor{j}' for j in range(48)]:
   p=root/k/'constant/polyMesh';assert all((p/f).exists() or (p/(f+'.gz')).exists() for f in ['points','faces','boundary','owner','neighbour']+(['cellProcAddressing','faceProcAddressing','pointProcAddressing','boundaryProcAddressing'] if k else []))
  for name,body in [('controlDict',f'application reconstructPar; startFrom startTime; startTime {end}; stopAt endTime; endTime {end}; deltaT 0.001; writeControl timeStep; writeInterval 1; timeFormat general; timePrecision {prec}; writeFormat binary;'),('fvSchemes','ddtSchemes { default Euler; } gradSchemes { default Gauss linear; } divSchemes { default none; } laplacianSchemes { default Gauss linear corrected; } interpolationSchemes { default linear; } snGradSchemes { default corrected; }'),('fvSolution','solvers {}')]:
   (root/'system'/name).write_text('FoamFile\n{\nversion 2.0;\nformat ascii;\nclass dictionary;\nobject '+name+';\n}\n'+body+'\n')
