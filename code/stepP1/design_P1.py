"""L26.12 P1 设计量（Lead 11-30）：只用训练风暴（2015–2020，275 场）定联合特征集与探针系数；检验风暴（2021）不参与。"""
import json,numpy as np
from scipy.stats import spearmanr
c=json.load(open('step2/cohort_2021.json'));F=np.load('step2/sae_final/features.npy')
tr=np.array([r['year']<2021 for r in c]);p=np.array([r['pres_hpa'] for r in c],float)
ok=tr&np.isfinite(p);Ft=F[ok];pt=p[ok]
rho=np.array([spearmanr(Ft[:,k],pt)[0] if Ft[:,k].std()>0 else 0 for k in range(F.shape[1])]);rho=np.nan_to_num(rho)
S=[int(k) for k in np.argsort(rho)[:10]]          # 10 个训练 ρ 最负（越强越低压）的特征
mu=Ft.mean(0);sd=Ft.std(0)+1e-8;X=(Ft-mu)/sd;y=pt-pt.mean()
rng=np.random.default_rng(2612);fold=rng.permutation(len(y))%5
def fit(X,y,l):return np.linalg.solve(X.T@X+l*np.eye(X.shape[1]),X.T@y)
best=None
for l in [1,10,100,1e3,1e4,1e5]:
 e=[];
 for f in range(5):
  w=fit(X[fold!=f],y[fold!=f],l);e.append(np.mean((X[fold==f]@w-y[fold==f])**2))
 if best is None or np.mean(e)<best[1]:best=(l,np.mean(e))
w=fit(X,y,best[0])/sd   # 原始特征单位的系数（压强/激活）
out={'train_n':int(ok.sum()),'test_n':int((~tr).sum()),'split':'train=2015–2020, test=2021 (cohort_2021.json year)','joint_S':S,'joint_rho_train':[float(rho[k]) for k in S],'ridge_lambda':best[0],'ridge_cv_mse':float(best[1]),'probe_w_feature':w.tolist()}
json.dump(out,open('stepP1/design_P1.json','w'),indent=1)
print(out['train_n'],out['test_n'],S,[round(rho[k],3) for k in S],best)
