import re,sys,csv,json,numpy as np
from pathlib import Path as P
def field(path,n,k=1):
 b=path.read_bytes(); m=re.search(rb'\binternalField\s+nonuniform\s+\S+\s+(\d+)\s*\(',b)
 if not m:
  u=re.search(rb'\binternalField\s+uniform\s+([^;]+);',b);assert u and k==1,path
  return np.full(n,float(u[1]))
 assert int(m[1])==n,path
 if re.search(rb'format\s+binary;',b[:m.start()]):
  a=np.frombuffer(b,'<f8',count=n*k,offset=m.end()).copy()
 else:
  end=b.index(b';',m.end());a=np.fromstring(b[m.end():end].translate(bytes.maketrans(b'()',b'  ')),sep=' ')
 assert len(a)==n*k,path
 return a.reshape(n,k) if k>1 else a


from scipy.interpolate import LinearNDInterpolator
pairs={'W2c':('C1','C2'),'W2-20':('A1','A2'),'W2-10':('A3','A4')}
X=np.arange(-10,81)/20
out=P('out')
def extract(arm):
 grid,=[g for g,v in pairs.items() if arm in v];n={'W2c':840200,'W2-20':2209280,'W2-10':1104640}[grid]
 nu=json.load(open('nu.json'))[arm]['nu'];root=P(arm);t=(root/'time.txt').read_text()
 def get(name,k=1):
  f,=[x for x in root.glob('*/'+name) if x.is_file()];assert float(f.parent.name)==float(t);return field(f,n,k)

 C=get('C',3); ratio=get('nut')/nu
 assert nu>0 and np.isfinite(C).all()
 nz=10 if grid=='W2-10' else 20
 z=np.round(C[:,2],7); levels=np.unique(z);assert len(levels)==nz
 assert np.allclose(levels,(np.arange(nz)+.5)*4/nz,atol=1e-6)
 ids=[]
 for h in levels:
  ix=np.flatnonzero(z==h); x,y=C[ix,:2].round(8).T;ids.append(ix[np.lexsort((y,x))])
 ids=np.array(ids);xy=C[ids[0],:2];assert np.allclose(C[ids,:2],xy,atol=1e-7,rtol=0)
 assert len(np.unique(xy.round(8),axis=0))==len(xy)
 names=(root/'fields.txt').read_text().split();means=[k for k in names if k not in ('nut','IDDESDeltaPaper.fd')]
 if 'IDDESDeltaPaper.fd' in names:
  fd=get('IDDESDeltaPaper.fd');print('fd range',arm,fd.min(),fd.max());assert fd.min()>=0 and fd.max()<=1
 values=np.column_stack([v[ids].mean(axis=0) for v in [ratio]+[get(k)/nu for k in means]])
 samples=[]
 for sign in [1,-1]:
  x,y=xy.T;y=y*sign;mask=(x>-.8)&(x<4.4)&(y>.5)&(y<1.6)
  f=LinearNDInterpolator(np.column_stack([x[mask],y[mask]]),values[mask])
  samples.append(f(X[None,:],np.array(H)[:,None]))
 v=np.array(samples);assert np.isfinite(v).all() and (v>=0).all()
 np.savez(arm+'.npz',v=v,time=t,nz=nz,nu=nu,mean=means[0] if means else '',xy=xy)
H=[.55,.6,.7,.8]
def plot():
 import matplotlib.pyplot as plt
 rows=[]
 for grid,pair in pairs.items():
  data=[np.load(k+'.npz') for k in pair];assert np.allclose(data[0]['xy'],data[1]['xy'],rtol=0,atol=1e-7)
  m=max(d['v'].shape[-1] for d in data)
  fig,axes=plt.subplots(4,2*m,figsize=(10*m,11),layout='constrained',sharex=True,sharey='row')
  fig.suptitle(grid+' | R50.1 r1 read1.tar | spanwise mean at fixed coordinates')
  for arm,d,color,label in zip(pair,data,['tab:blue','tab:orange'],[r'$\Delta_{max}$',r'$\Delta_R$']):
   for k,name in enumerate(['nut']+([str(d['mean'])] if str(d['mean']) else [])):
    for s,sign in enumerate([1,-1]):
     for j,h in enumerate(H):
      ax=axes[j,2*k+s];v=d['v'][s,j,:,k];ax.plot(X,v,color=color,label=label+' '+arm)
      ax.set(title=f'{name}   y/D={sign*h:+.2f}',xlim=(-.5,4),yscale='log');ax.grid(alpha=.2);ax.legend(fontsize=8)
      if j==3:ax.set_xlabel('x/D')
      if s==0:ax.set_ylabel(r'$\langle\nu_t/\nu\rangle_z$')
      for x,b in zip(X,v):rows.append(dict(source='R50.1 r1 read1.tar',grid=grid,case=arm,time=str(d['time']),field=name,x_D=x,y_D=sign*h,nz=int(d['nz']),nu=float(d['nu']),nut_over_nu=b))
  file=out/(grid+'_fixed.png');fig.savefig(file,dpi=160);plt.close(fig);assert plt.imread(file).size
 table=out/'fixed.csv'
 with table.open('x',newline='') as f:
  w=csv.DictWriter(f,fieldnames=rows[0]);w.writeheader();w.writerows(rows)
 rr=list(csv.DictReader(table.open()));assert len(rr)==len({(r['case'],r['field'],r['y_D'],r['x_D']) for r in rr});assert sum(r['field']=='nut' for r in rr)==4368
if __name__=='__main__':
 if sys.argv[1]=='plot':plot()
 else:extract(sys.argv[1])
