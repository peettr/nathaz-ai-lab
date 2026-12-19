import re,sys,csv,json,numpy as np
from pathlib import Path as P
from regions import regions
from panels import pairs,slice2,plot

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

def main(arm):
 out=P('out');table=out/'regions.csv'
 if arm=='plot':
  rows=list(csv.DictReader(table.open()));assert len(rows)==18 and sum(r['delta_median']=='未输出' for r in rows)==9
  data={}
  for pair in pairs.values():
   for a in pair:
    with np.load(a+'.npz') as f:data[a]=(f['xy'],f['ratio'],str(f['time']))
  plot(data,out);return
 grid,=[g for g,v in pairs.items() if arm in v];n={'W2c':840200,'W2-20':2209280,'W2-10':1104640}[grid]
 nu=json.load(open('nu.json'))[arm]['nu'];root=P(arm);t=(root/'time.txt').read_text()
 def get(name,k=1):
  f,=[x for x in root.glob('*/'+name) if x.is_file()];assert float(f.parent.name)==float(t);return field(f,n,k)
 C,V,nut=get('C',3),get('V'),get('nut');delta=get('delta') if arm in ('C2','A2','A4') else None
 rows=[]
 for r in regions(C,V,nut,nu,delta):
  if delta is None:r['delta_median']='未输出'
  rows.append(dict(source='R50.1 r1 read1.tar',grid=grid,case=arm,time=t,**r))
 with table.open('a',newline='') as f:
  w=csv.DictWriter(f,fieldnames=rows[0]);
  if not f.tell():w.writeheader()
  w.writerows(rows)
 xy,v=slice2(C,nut/nu);print('SLICE',arm,len(v),v.min(),v.max());np.savez(arm+'.npz',xy=xy,ratio=v,time=t)
if __name__=='__main__':main(sys.argv[1])
