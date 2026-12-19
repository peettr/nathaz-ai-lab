from data100 import *
from prepare import reference,metrics,emit
import sys
root=Path(__file__).resolve().parent
G=geometry();L=json.loads(checked(root/'validation.json','487077280ba8952f70b9e275263d2b04e1323c95ecb7fed414946aea8707330a'))
assert len(G)==20 and len(L)==200 and {(r['frame'],r['index']) for r in L}=={(c,i) for c in G for i in range(10)}
if sys.argv[1]=='check':print('PASS',len(L));sys.exit()
logs={}
for r in L:
 c,i=r['frame'],r['index'];n=int(G[c]['floor_count']);p=root.parent/r['path'];r['path']=str(p);d=p.parent
 assert r['split']==G[c]['split']=='validation' and r['kind']=='EQ' and d.parent==root.parent and p.name==f'{c}_EQ_{i:02d}.npy'
 if d not in logs:logs[d]=(r['log'],[json.loads(a) for a in checked(d/'run.stdout',r['log']).splitlines() if a.startswith(b'{')])
 h,z=logs[d];assert h==r['log'];z=[a for a in z if a.get('case')==c and a.get('index')==i and a.get('kind')=='EQ']
 assert [a['sha256'] for a in z if a['stage']=='load']==[r['load_sha256']]
 assert [a['peak_native'][n:2*n] for a in z if a['stage']=='written']==[r['peak_native']]
 x=np.load(io.BytesIO(checked(root.parent/r['cache'],r['cache_sha256'])),allow_pickle=False);y=response(r,n)[:,n:2*n].astype(float)
 a,b,info=reference(None,r,x,G);assert a.shape==b.shape==y.shape
 def score(u):
  s=metrics(u,y,r);s['centered']=float(np.linalg.norm((u-u.mean(0))-(y-y.mean(0)))/np.linalg.norm(y-y.mean(0)));return s
 emit('pair',frame=c,index=i,B0=score(a),B0e=score(b),**info)
emit('end',count=len(L))
