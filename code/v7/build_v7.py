"""Derive v7 from the frozen v6 driver; fails if expected anchors drift."""
from pathlib import Path

root = Path(__file__).resolve().parent
s = (root.parent/'v6/full_v6_r2_diskguard.py').read_text()

def swap(a,b):
    global s
    assert s.count(a)==1, a
    s=s.replace(a,b)

def section(a,b,new):
    global s
    i=s.index(a); j=s.index(b,i)
    s=s[:i]+new+'\n\n'+s[j:]

s=s.replace('gates_v6.json','gates_v7.json').replace('L26.16 v6:', 'L26.16 v7:').replace('"""Disk-only diagnostic.', '"""Disk-only diagnostic.').replace("'ebm'","'mlp'").replace("['ebm_ensemble_shap']","['mlp_ensemble_shap']").replace(",'interpret-core'",'').replace('# Retain v6 NPZ member order as well as values.','# Retain deterministic NPZ member order.')
swap('from interpret.glassbox import ExplainableBoostingRegressor', '''import warnings
from sklearn.cluster import KMeans
from sklearn.exceptions import ConvergenceWarning
from sklearn.neural_network import MLPRegressor
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler''')
swap("'mlp': ExplainableBoostingRegressor(interactions='5x', max_interaction_bins=32,\n            outer_bags=8, n_jobs=1, random_state=seed)","""'mlp': make_pipeline(StandardScaler(), MLPRegressor(hidden_layer_sizes=(64,64),
            solver='adam', max_iter=2000, early_stopping=True, validation_fraction=.1,
            n_iter_no_change=50, tol=1e-6, random_state=seed))""")
section('def ebm_native(', 'def fresh_model(', '''def summarize_background(background,n_roof,deadline):
    """Weighted 100-center k-means. Snap only roof block to a valid category."""
    bounded(deadline)
    roof_codes(background,n_roof)
    km=KMeans(n_clusters=100,n_init=10,random_state=SEED).fit(background)
    weights=np.bincount(km.labels_,minlength=100).astype(float)
    centers=km.cluster_centers_.copy()
    roof=np.argmax(centers[:,:n_roof],axis=1)
    centers[:,:n_roof]=np.eye(n_roof)[roof]
    roof_codes(centers,n_roof)
    return centers,weights/weights.sum()


def kernel_shap(model,x,summary,n_roof,deadline,nsamples=256):
    """Grouped KernelSHAP via constrained weighted least squares.

    With seven semantic inputs there are 126 nontrivial masks, so a 256
    coalition budget enumerates them all. The background is still approximate.
    """
    centers,weights=summary
    if nsamples!=256 or centers.shape!=(100,n_roof+6):
        raise ValueError('Expected KernelSHAP budget 256 and 100 background centers')
    roof_codes(x,n_roof); roof_codes(centers,n_roof)
    masks=BITS[:,[0]*n_roof+list(range(1,7))]
    z=BITS[1:-1].astype(float); card=z.sum(axis=1).astype(int)
    kw=np.sqrt([6/(math.comb(7,k)*k*(7-k)) for k in card])
    design=(z[:,:6]-z[:,6,None])*kw[:,None]
    out=np.empty((len(x),7))
    for i in range(0,len(x),4):
        bounded(deadline)
        pts=x[i:i+4]
        mixed=np.where(masks[None,:,None,:],pts[:,None,None,:],centers[None,None,:,:])
        game=predict(model,mixed.reshape(-1,x.shape[1])).reshape(len(pts),128,100)@weights
        change=game[:,-1]-game[:,0]
        target=(game[:,1:-1]-game[:,0,None]-change[:,None]*z[:,6])*kw
        coef=np.linalg.lstsq(design,target.T,rcond=None)[0].T
        out[i:i+len(pts)]=np.column_stack((coef,change-coef.sum(axis=1)))
    return out


def fit_counted(model,x,y):
    with warnings.catch_warnings(record=True) as got:
        warnings.simplefilter('always',ConvergenceWarning)
        model.fit(x,y)
    count=sum(issubclass(w.category,ConvergenceWarning) for w in got)
    for w in got:
        if not issubclass(w.category,ConvergenceWarning):
            warnings.warn_explicit(w.message,w.category,w.filename,w.lineno)
    model.convergence_warning_count_=count
    return model


def convergence_count(models_):
    return sum(m.convergence_warning_count_ for m in models_)''')
swap('model.set_params(max_rounds=8, outer_bags=2, interactions=2, max_bins=16, min_samples_leaf=2)','model.set_params(mlpregressor__max_iter=8, mlpregressor__n_iter_no_change=3)')
section('    # Select the GBM', 'def ensemble_predict(', '''    grids={'gbm':candidates,'mlp':tuple({'mlpregressor__alpha':a} for a in (1e-4,1e-3,1e-2))}
    def tune():
        inner=[]
        for tr,va in GroupKFold(n_splits=3).split(keys,groups=groups):
            inner.append((*features([keys[i] for i in tr],data,roofs),
                          *features([keys[i] for i in va],data,roofs)))
        result={}
        for kind,grid in grids.items():
            scores=[]
            for cfg in grid:
                error=0.; n=0; warns=0
                for xt,yt,xv,yv in inner:
                    bounded(deadline)
                    model=fit_counted(fresh_model(kind,SEED,fixture).set_params(**cfg),xt,yt)
                    error+=float(np.sum((predict(model,xv)-yv)**2)); n+=len(yv)
                    warns+=model.convergence_warning_count_
                scores.append({'params':cfg,'rmse':math.sqrt(error/n),'n_points':n,'convergence_warnings':warns})
            result[kind]={'selected':min(scores,key=lambda row:row['rmse']),
                          'candidates':scores,'inner_folds':3}
        return result
    tuning=store.once(prefix+'_tune',tune)
    ensemble={k:[] for k in ('mlp','gbm')}
    def fit(kind,seed):
        bounded(deadline)
        return fit_counted(fresh_model(kind,seed,fixture).set_params(**tuning[kind]['selected']['params']),x,y)
    for i,seed in enumerate(SEEDS):
        for kind in ensemble:
            ensemble[kind].append(store.once(f'{prefix}_fit_{kind}_{i:02d}',lambda:fit(kind,seed)))
    for kind,ms in ensemble.items():
        tuning[kind]['ensemble_convergence_warnings']=convergence_count(ms)
    return ensemble,tuning''')
swap("'sse':sse,'gbm_inner_tuning':tuning", "'sse':sse,'inner_tuning':tuning")
swap("method=dict(gbm='grouped path-dependent TreeSHAP (exact coalition enumeration)', ebm='training-weight-centered native terms; split interaction half each')", "method=dict(gbm='grouped path-dependent TreeSHAP (exact coalition enumeration)', mlp='grouped KernelSHAP: nsamples=256, all 126 interior masks, weighted k-means 100 centers with roof one-hot projected')")
swap("    if not results['gate0']['pass'] and not fixture:\n", """    results['convergence_warnings']={
        'outer_tuning_mlp':sum(c['convergence_warnings'] for fold in results['gate0']['folds']
                               for c in fold['inner_tuning']['mlp']['candidates']),
        'outer_ensemble_mlp':sum(fold['inner_tuning']['mlp']['ensemble_convergence_warnings']
                                for fold in results['gate0']['folds'])}
    if not results['gate0']['pass'] and not fixture:
""")
swap("    fitted,results['gbm_full_dev_inner_tuning']=fit_ensembles(keys,data,roofs,deadline,fixture,store,\"dev\")", """    fitted,results['full_dev_inner_tuning']=fit_ensembles(keys,data,roofs,deadline,fixture,store,"dev")
    mlp_tune=results['full_dev_inner_tuning']['mlp']
    results['convergence_warnings'].update(dev_tuning_mlp=sum(c['convergence_warnings'] for c in mlp_tune['candidates']),
        dev_ensemble_mlp=mlp_tune['ensemble_convergence_warnings'])""")
swap("        if kind=='gbm':\n            model.set_params(**results['gbm_full_dev_inner_tuning']['selected']['params'])\n        labels=np.random.default_rng(seed+17001).permutation(y)\n        return model.fit(x,labels)","""        model.set_params(**results['full_dev_inner_tuning'][kind]['selected']['params'])
        labels=np.random.default_rng(seed+17001).permutation(y)
        return fit_counted(model,x,labels)""")
swap('input_shift_spearman=shift_r,pass_components=passed)', 'input_shift_spearman=shift_r,pass_components=passed, randomized_fit_convergence_warnings=convergence_count(randomized))')
swap("    for label in ('1b','1c','1d'):", "    results['convergence_warnings']['randomized_mlp']=per_model['mlp']['randomized_fit_convergence_warnings']\n    for label in ('1b','1c','1d'):")
swap("    def alternate_method(kind,ms):\n        method_fn=tree_path_shap if kind=='gbm' else ebm_native", """    summary=store.once('kernel_background',lambda:summarize_background(background,r,deadline))
    results['method_vs_exact_nine_regions']={}
    diagnostic_idx=np.linspace(0,len(regions)-1,min(9,len(regions)),dtype=int)
    def alternate_method(kind,ms):
        method_fn=tree_path_shap if kind=='gbm' else lambda m,p,r,d:kernel_shap(m,p,summary,r,d)""")
swap("        # Retain deterministic NPZ member order.", """        other=arrays[f'{kind}_alternate_method']
        diff=other[diagnostic_idx]-avg[diagnostic_idx]
        results['method_vs_exact_nine_regions'][kind]=dict(n_regions=len(diagnostic_idx),
            regions=[list(regions[i]) for i in diagnostic_idx],
            mae=float(np.abs(diff).mean()),rmse=float(np.sqrt(np.mean(diff**2))),
            max_abs=float(np.abs(diff).max()),
            per_region=[dict(region=list(regions[i]),mae=float(np.abs(d).mean()),
                             rmse=float(np.sqrt(np.mean(d**2))),max_abs=float(np.abs(d).max()))
                        for i,d in zip(diagnostic_idx,diff)])
        # Retain deterministic NPZ member order.""")
swap("    results['verdict']=verdict", "    results['verdict']=verdict")
(root/'full_v7.py').open('x').write(s)
