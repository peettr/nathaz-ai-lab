#!/usr/bin/env python3
"""Local synthetic-only integration test; force routing, never change computed gates."""
import csv
import io
import json
import sys
import warnings
import zipfile
from pathlib import Path

import numpy as np
from sklearn.exceptions import ConvergenceWarning
from sklearn.linear_model import Ridge
import full_v7 as w


def main(root):
    coords, stats = root/'synthetic.csv', root/'synthetic.npz'
    winds = (0,)
    rng = np.random.default_rng(42)
    rows = []
    with zipfile.ZipFile(stats, 'x') as z:
        for i in range(12):
            roof = ('gable roof','hip roof','flat roof')[i % 3]
            h = 12 if i >= 9 else (4,8,16)[i//3]
            case = f'SYN_{i:02d}'
            points = np.array([[-.8,-.9],[-.7,-.8],[-.6,-.6], [.7,.65],[.9,.65],[.7,.9]])
            if i == 0:
                points[:,1] = points[:,0]
            for j,(u,v) in enumerate(points,1):
                rows.append(dict(lib='noeaves',face_type='ROOF',case=case,tap=j,
                                 roof=roof,pitch=5+i%3,H0=h,D=15+i%3,u=u,v=v))
            for wind in winds:
                name=f'{case}_{wind:03d}.npy'
                if h == 12:
                    z.writestr(name, b'POISON: sealed member must not be read')
                else:
                    cp = np.zeros((4,len(points)))
                    cp[0] = .03*h+.13*points[:,0]+.18*points[:,1] + .21*(i%3)+rng.normal(0,.002,len(points))
                    payload=io.BytesIO(); np.save(payload,cp,allow_pickle=False)
                    z.writestr(name, payload.getvalue())
    with coords.open('x',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0])); writer.writeheader(); writer.writerows(rows)
    # Intentional planar degeneracy: verify nearest fallback outputs, not merely a counter.
    ref={'points':np.array([[0.,0.],[1.,1.],[2.,2.]]),'y':np.array([1.,3.,9.])}
    np.testing.assert_array_equal(w.spatial_match_robust(ref,{'points':np.array([[.1,.1],[1.9,1.9]])}),[1.,9.])
    audit=w.new_audit()
    with zipfile.ZipFile(stats) as z:
        try:
            w.read_cp_member(z,'SYN_09_000.npy','SYN_09', {'SYN_09'}, {'SYN_00'}, audit)
        except PermissionError:
            pass
        else:
            raise AssertionError('sealed access was not blocked')
    assert audit['sealed_attempted']==1 and audit['sealed_opened']==0 and audit['dev_opened']==0
    # Independent Ridge known answer with two roof categories and 1000 real fixture background rows.
    codes=np.arange(1000)%2
    x=w.encode(np.column_stack([codes,rng.normal(size=(1000,6))]),2)
    ridge=Ridge().fit(x,[邮箱](1,9))
    probe=x[:8]
    np.testing.assert_allclose(w.exact_shap(ridge,probe,x,2),w.to_groups((probe-x.mean(axis=0))*ridge.coef_,2),atol=1e-12)
    # Independent path-SHAP known answer on a one-split tree: only semantic H0 matters.
    tree=w.HistGradientBoostingRegressor(max_iter=1,max_leaf_nodes=2,min_samples_leaf=10,early_stopping=False).fit(x,(x[:,3]>0).astype(float))
    attr=w.tree_path_shap(tree,probe,2,float('inf'))
    assert np.all(attr[:,[0,1,3,4,5,6]]==0) and np.any(attr[:,2]!=0)
    summary=w.summarize_background(x,2,float("inf"))
    np.testing.assert_allclose(w.kernel_shap(ridge,probe,summary,2,float("inf")),w.to_groups((probe-summary[1]@summary[0])*ridge.coef_,2),atol=1e-12)
    with warnings.catch_warnings():
        warnings.simplefilter('ignore',ConvergenceWarning)
        result=w.run(coords,stats,root/'out',120,fixture=True)
    assert len(result['gate0']['folds'])==5
    held_out=[case for fold in result['gate0']['folds'] for case in fold['test_buildings']]
    assert sorted(held_out)==[f'SYN_{i:02d}' for i in range(9)]
    assert result['access']['sealed_attempted']==result['access']['sealed_opened']==0
    assert result['access']['dev_opened']==result['access']['dev_decoded']==9
    assert result['spatial_fallbacks']['qhull']>0
    assert result['gate1']['ridge_exact_max_abs_error']<1e-12
    assert result['gate2']['noise_floor_same_checkpoint']['mlp']['pass']
    assert result['gate2']['noise_floor_same_checkpoint']['gbm']['pass']
    assert result['gate2']['status']==result['gate2b']['status']=='done'
    for kind,pairs in result['single_model_cross_seed'].items():
        assert len(pairs['pairs'])==45, kind
    with np.load(root/'out'/'attr_signed_regions.npz',allow_pickle=False) as data:
        for kind in ('mlp','gbm'):
            single=data[kind+'_single_shap']
            raw=data[kind+'_probe_shap']
            assert single.shape==(10,2,7)
            np.testing.assert_allclose(data[kind+'_ensemble_shap'], np.median(raw.mean(axis=0),axis=1))
            np.testing.assert_allclose(data[kind+'_group1_shap'], np.median(raw[:5].mean(axis=0),axis=1))
            np.testing.assert_allclose(data[kind+'_group2_shap'], np.median(raw[5:].mean(axis=0),axis=1))
            assert np.all(np.isfinite(data[kind+'_alternate_method']))
    prediction=root/'out'/'predictions_frozen.csv'
    assert prediction.stat().st_size>0
    assert w.gate0.sha256(prediction)==result['predictions']['sha256']
    with prediction.open(newline='') as f:
        assert all(row['parameter'] in row['common_top5'].split('>') for row in csv.DictReader(f))
    print('SYNTHETIC ONLY; stage routing forced, actual gate metrics preserved; no production inputs used')
    print('Five stages:', {k:result[k]['status'] for k in ('gate0','gate1','gate2','gate2b','predictions')})
    print('Unmodified fixture decisions:', {k:result[k]['pass'] for k in ('gate0','gate1','gate2','gate2b')})
    print('Ridge exact SHAP max abs error:', result['gate1']['ridge_exact_max_abs_error'])
    print('Background rows each / overlap:', result['config']['background_rows_each'],result['config']['background_row_overlap'])
    print('Path TreeSHAP one-split known answer and grouped KernelSHAP additive recovery: verified')
    print('Cp member audit:', json.dumps(result['access']), '; explicit blocked sealed request also verified')
    print('Qhull nearest fallback:', result['spatial_fallbacks']['qhull'])
    print('Cross-seed single-model pairs per proxy: 45; NPZ arrays independently checked')
    print('Synthetic frozen CSV:', result['predictions']['n_rows'], 'rows, sha256', result['predictions']['sha256'])


if __name__=='__main__':
    main(Path(sys.argv[1]))
