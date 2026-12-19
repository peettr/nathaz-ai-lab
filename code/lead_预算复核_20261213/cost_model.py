import csv,math,collections,sys
import numpy as np
D=sys.argv[1]
g={x['geometry_id']:x for x in csv.DictReader(open(D+'/packages_v5_16d815b7/v5_F178_16d815b7/geometry_manifest.csv')) if x['family']=='frame'}
rows=[l.strip().split(',') for l in open(D+'/lead_预算复核_20261213/frame_times.csv')]
X=[];Y=[];K=[];tab=collections.defaultdict(list)
done=set()
for c,n,k,m,s in rows:
    f,b=int(g[c]['floor_count']),int(g[c]['bay_count']);n=int(n)
    if k=='WIND':X.append([1,math.log(f),math.log(b+1)]);Y.append(math.log(float(s)*(1 if n else .95)));K.append((c,f,b,n,float(s)))
    tab[k,b].append(float(s))
    done.add(c)
X=np.array(X);Y=np.array(Y);w,*_=np.linalg.lstsq(X,Y,rcond=None);r=Y-X@w
# leave-one-frame-out
loo=[]
for i in range(len(Y)):
    m=[j for j in range(len(Y)) if K[j][0]!=K[i][0]];q,*_=np.linalg.lstsq(X[m],Y[m],rcond=None);loo.append(Y[i]-X[i]@q)
print('coef',w,'resid sd',r.std(),'LOO sd',np.std(loo),'exp-mean corr',np.exp(r).mean(),'n',len(Y))
for t in sorted(K,key=lambda t:(t[1],t[2])):print(t)
v5=list(csv.DictReader(open(D+'/replan_batches_v5_16d815b7.csv')))
submitted=set(a for a in sys.argv[2:])
tot=collections.Counter();n=collections.Counter();old=0
for x in v5[10:]:
    c=x['case']
    if c in submitted: continue
    f,b=int(g[c]['floor_count']),int(g[c]['bay_count'])
    h=math.exp(np.dot(w,[1,math.log(f),math.log(b+1)]))*np.exp(r).mean()*10/3600*1.09
    tot[x['split']]+=h;n[x['split']]+=1;old+=float(x['estimated_core_h'])
    tot['b%d'%b]+=h;n['b%d'%b]+=1
print({k:(n[k],round(v,1)) for k,v in tot.items()});print('remaining new',round(sum(v for k,v in tot.items() if k[0]!='b' or k=='b'),1),'v5 table',round(old,1))
