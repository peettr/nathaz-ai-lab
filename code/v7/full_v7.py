#!/usr/bin/env python3
"""L26.16 v7: development-only two-proxy ensemble and exact grouped Shapley.
Use the unchanged gate0.py beside this file (staged run) or from sibling v3/.
R2 adds resumable I/O only. Keep stage/ private and under the persistent run root.
"""
import argparse
import csv
import fcntl
import gzip
import os
import pickle
import platform
import signal
import tempfile
from contextlib import contextmanager
import io
import itertools
import json
import math
import sys
import time
import zipfile
from collections import defaultdict
from importlib.metadata import version
from pathlib import Path

import numpy as np
from scipy.spatial import QhullError
from scipy.interpolate import NearestNDInterpolator
from scipy.stats import spearmanr
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.linear_model import Ridge
from sklearn.model_selection import GroupKFold
import warnings
from sklearn.cluster import KMeans
from sklearn.exceptions import ConvergenceWarning
from sklearn.neural_network import MLPRegressor
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

v3 = Path(__file__).resolve().parent.parent / 'v3'
if not Path(__file__).with_name('gate0.py').is_file():
    sys.path.insert(0, str(v3))
import gate0

SPATIAL_FALLBACKS = {'qhull': 0, 'under_three': 0, 'outside_hull_points': 0}

def spatial_match_robust(ref, target):
    """Match baseline points; degenerate faces use the existing nearest baseline."""
    src, dst = ref['points'], target['points']
    nearest = lambda points: NearestNDInterpolator(src, ref['y'])(points)
    if len(src) < 3:
        SPATIAL_FALLBACKS['under_three'] += 1
        return np.asarray(nearest(dst))
    try:
        from scipy.interpolate import LinearNDInterpolator
        linear = np.asarray(LinearNDInterpolator(src, ref['y'], fill_value=np.nan)(dst))
    except QhullError:
        SPATIAL_FALLBACKS['qhull'] += 1
        return np.asarray(nearest(dst))
    missing = ~np.isfinite(linear)
    SPATIAL_FALLBACKS['outside_hull_points'] += int(np.count_nonzero(missing))
    if np.any(missing):
        linear[missing] = nearest(dst[missing])
    return linear

gate0.spatial_match = spatial_match_robust

SOURCE = gate0.SOURCE
SEED = gate0.SEED
FEATURES = ('roof', 'pitch', 'H0', 'D', 'direction', 'u', 'v')
THRESH_J, THRESH_R = .6, .7
SEEDS = tuple(range(SEED, SEED+10))
WINDS = tuple(range(0, 91, 15))
STATS_HASH = '7bff3edaef3b1a33c6623635caa2661e4e716203f1c4e99e62bf4ba6a37b3b92'
class Deadline(Exception): pass
class GuardStop(Deadline): pass

WRITE_LIMIT = 900_000_000
FILE_LIMIT = 3_000
ROOT_LIMIT = 1_000_000_000
STOP_AVAILABLE = 450_000_000_000
STOP_RESERVE = 1_048_576


def bounded(deadline):
    if time.monotonic() >= deadline: raise Deadline('soft deadline')


def atomic_write(path, payload, *, replace=False):
    if not replace and path.exists():
        if path.read_bytes() != payload:
            raise ValueError(f'Refusing to overwrite different output: {path}')
        return
    fd, name = tempfile.mkstemp(prefix='.tmp-', dir=path.parent)
    try:
        with os.fdopen(fd,'wb') as f:
            f.write(payload); f.flush(); os.fsync(f.fileno())
        os.replace(name, path)
        dirfd = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(dirfd)
        finally:
            os.close(dirfd)
    finally:
        Path(name).unlink(missing_ok=True)


def json_bytes(data):
    return json.dumps(data,ensure_ascii=False,indent=2,allow_nan=False).encode('utf-8')


class StageStore:
    """Single-writer checkpoints. Resume only from this run's trusted private stage directory.

    Compressed pickle is required for model state; never accept third-party stage files.
    Each committed unit contains a contemporaneous audit and its result.
    """
    def __init__(self, path, identity, audit, write_root=None):
        self.path = path
        self.audit = audit
        self.identity = identity
        self.write_root = write_root
        self.current = None
        self.last = None
        self.reused = 0
        self.committed = 0

    @contextmanager
    def locked(self):
        self.path.mkdir(mode=0o700, parents=True, exist_ok=True)
        attr = self.path.lstat()
        if self.path.is_symlink() or attr.st_uid != os.getuid() or attr.st_mode & 0o077:
            raise PermissionError('Use an owner-only, non-symlink stage directory')
        fd = os.open(self.path/'.lock', os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            manifest = self.path/'identity.json'
            if not manifest.exists() and any(p.name != '.lock' and not p.name.startswith('.tmp-') for p in self.path.iterdir()):
                raise ValueError('Stage directory has checkpoints but no identity')
            atomic_write(manifest,json_bytes(self.identity))
            for path in self.path.glob('.tmp-*'):
                path.unlink()
            progress = self.path/'progress.json'
            if progress.exists():
                previous = json.loads(progress.read_bytes())
                self.audit.update(previous['access'])
                self.last = previous['last_completed']
            yield self
        finally:
            os.close(fd)

    def progress(self, state, reason=None):
        data = dict(state=state,reason=reason,current=self.current,last_completed=self.last,
                    access=dict(self.audit),committed_this_attempt=self.committed,reused_this_attempt=self.reused)
        atomic_write(self.path/'progress.json',json_bytes(data),replace=True)

    def check_write(self, nbytes):
        # Reserve a MiB for stop/receipt metadata. Include all files already in the run root.
        if self.write_root is None:
            return
        total = 0
        attempt = self.path.parent.resolve()
        own_bytes = own_files = 0
        for root, dirs, files in os.walk(self.write_root,followlinks=False):
            for name in (*dirs,*files):
                path = Path(root)/name
                st = path.lstat()
                total += max(st.st_size,st.st_blocks*512)
                if path.is_relative_to(attempt):
                    own_bytes += st.st_size
                    own_files += name in files
        fs = os.statvfs(self.write_root)
        if fs.f_bavail * fs.f_frsize < STOP_AVAILABLE:
            raise GuardStop('group Available below 450e9 B')
        if own_bytes + nbytes + STOP_RESERVE > WRITE_LIMIT or own_files + 16 > FILE_LIMIT:
            raise GuardStop('r2 write cap (includes stop/receipt reserve)')
        if total + nbytes + STOP_RESERVE > ROOT_LIMIT:
            raise GuardStop('1 GB run-root write cap')

    def once(self, key, fn):
        parent = self.current
        self.current = key
        path = self.path/(key+'.pkl.gz')
        if path.is_symlink():
            raise PermissionError(f'Symlink checkpoint: {path}')
        if path.exists():
            envelope = pickle.loads(gzip.decompress(path.read_bytes()))
            # Do not roll actual access totals back when replaying an older unit.
            for label,count in envelope['access'].items():
                self.audit[label] = max(self.audit[label],count)
            self.reused += 1
            self.current = parent
            return envelope['value']
        obj = fn()
        self.current = key
        payload = gzip.compress(pickle.dumps(dict(value=obj,access=dict(self.audit)),protocol=5),mtime=0)
        self.check_write(len(payload))
        atomic_write(path,payload)
        self.last=key
        self.committed+=1
        self.progress('running')
        self.current = parent
        return obj


def models(seed):
    return {
        'gbm': HistGradientBoostingRegressor(max_iter=180, learning_rate=.08,
            max_leaf_nodes=31, min_samples_leaf=30, l2_regularization=1., random_state=seed),
        'mlp': make_pipeline(StandardScaler(), MLPRegressor(hidden_layer_sizes=(64,64),
            solver='adam', max_iter=2000, early_stopping=True, validation_fraction=.1,
            n_iter_no_change=50, tol=1e-6, random_state=seed))}

# Eight balanced combinations (each of four dimensions has two prespecified levels).
GBM_GRID = tuple(dict(learning_rate=lr, max_iter=it, max_leaf_nodes=leaf,
                      min_samples_leaf=minleaf) for lr in (.05, .08)
                 for it in (180, 300) for leaf in (15, 31)
                 for minleaf in ((20,) if (lr == .05) == (leaf == 15) else (40,)))

def predict(model, x): return np.asarray(model.predict(x), float)

def rank_metric(a,b):
    a=np.asarray(a,float); b=np.asarray(b,float)
    if not (np.all(np.isfinite(a)) and np.all(np.isfinite(b))): return {'jaccard':None,'spearman':None,'pass':False}
    k=min(5,len(a)); ia=set(np.argsort(-np.abs(a),kind='stable')[:k]); ib=set(np.argsort(-np.abs(b),kind='stable')[:k])
    r=float(spearmanr(a,b).statistic) if np.std(a)>1e-13 and np.std(b)>1e-13 else None
    j=len(ia&ib)/len(ia|ib)
    return {'jaccard':j, 'spearman':r, 'pass':bool(j>=THRESH_J and r is not None and r>=THRESH_R)}

def zone(point, angle):
    # R25.1-13: theta=0 from -x, theta=90 from -y.
    u,v=point; t=np.deg2rad(angle)
    s=u*np.cos(t)+v*np.sin(t); q=-u*np.sin(t)+v*np.cos(t)
    return (int(np.searchsorted([-1/3,1/3],s)), int(np.searchsorted([-1/3,1/3],q)))

def make_probe(data, roofs):
    # Representative development-only taps, deterministic one per building, zone, wind.
    probe={}
    for key, ob in sorted(data.items()):
        x,_=features([key],data,roofs)
        for z in itertools.product(range(3),repeat=2):
            ids=np.flatnonzero([zone(p,key[1])==z for p in ob['points']])
            if len(ids):
                dest=(key[1],*z)
                probe.setdefault(dest,[]).append(x[ids[len(ids)//2]])
    return {k:np.asarray(v) for k,v in probe.items()}

def draw(probes, n=3):
    # Fixed sampling: three taps from three distinct development buildings per region.
    return {k:v[np.linspace(0,len(v)-1,min(n,len(v)),dtype=int)] for k,v in probes.items() if len(v)>=3}

def freeze_predictions(coords_path, model, roofs, ref, gbm, probes, out, expected_cases, store=None):
    """Freeze predictions using metadata only; never load sealed Cp/statistics members."""
    case_rows={}
    with open(coords_path,newline='') as f:
        for r in csv.DictReader(f):
            if r['lib']=='noeaves' and r['face_type']=='ROOF': case_rows.setdefault(r['case'],r)
    if len(case_rows) != expected_cases:
        raise ValueError('Unexpected metadata case count at freeze')
    pairs=[]
    case_geom={k:(v['roof'],round(float(v['pitch'])),float(v['H0']),float(v['D'])) for k,v in case_rows.items()}
    for a,b in itertools.combinations(sorted(case_geom),2):
        x,y=case_geom[a],case_geom[b]
        if x[0]!=y[0]:continue
        diff=[i for i in range(1,4) if x[i]!=y[i]]
        if len(diff)!=1:continue
        i=diff[0]
        if i==1 and (x[2]!=12 or y[2]!=12):continue
        if i==3 and (x[2]!=12 or y[2]!=12):continue
        if i==2 and not ({x[2],y[2]} in ({8.,12.},{12.,16.})):continue
        if i in (1,3):
            values=sorted({g[i] for g in case_geom.values() if g[0]==x[0] and g[2]==12})
            if sorted((x[i],y[i])) not in [values[j:j+2] for j in range(len(values)-1)]:continue
        left,right=(a,b) if x[i]<y[i] else (b,a)
        pairs.append((left,right,i))
    rows=[]
    for left,right,axis in pairs:
        for key,xx in sorted(probes.items()):
            attr_a,attr_b=ref[key],gbm[key]
            ta=set(np.argsort(-np.abs(attr_a),kind='stable')[:min(5,len(attr_a))]);tb=set(np.argsort(-np.abs(attr_b),kind='stable')[:min(5,len(attr_b))])
            common=ta&tb; feature_index=axis
            if feature_index not in common:continue
            old=xx.copy();new=xx.copy()
            for col,case in ((old,left),(new,right)):
                roof,pitch,height,depth=case_geom[case]
                col[:,:len(roofs)]=np.eye(len(roofs))[roofs.index(roof)]
                col[:,len(roofs):len(roofs)+3]=(pitch,height,depth)
            d=float(np.mean(ensemble_predict(model,new)-ensemble_predict(model,old)))
            signed=float(np.sign(attr_a[feature_index]))
            rows.append({'case_low':left,'case_high':right,'parameter':FEATURES[axis],
                'wind':key[0],'zone_stream':key[1],'zone_cross':key[2],
                'shap_sign':int(np.sign(signed)),'importance_order':'>'.join(FEATURES[j] for j in np.argsort(-np.abs(attr_a))),
                'direct_delta_cp':d,'direct_sign':int(np.sign(d)),'common_top5':'>'.join(FEATURES[j] for j in sorted(common))})
    p=Path(out)/'predictions_frozen.csv'
    if not rows:raise ValueError('No matching top-5 intervention predictions')
    f=io.StringIO(newline='')
    writer=csv.DictWriter(f,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
    payload=f.getvalue().encode('utf-8')
    if store is not None:
        store.check_write(len(payload))
    atomic_write(p,payload)
    return {'status':'frozen','n_pairs':len(pairs),'n_rows':len(rows),'path':str(p),'sha256':gate0.sha256(p)}

def new_audit():
    return dict(sealed_attempted=0, sealed_opened=0, dev_opened=0, dev_decoded=0)


def read_cp_member(archive, member, case, sealed, allowed, audit):
    # Derive the identity from the exact member being opened, not only the caller label.
    member_case, sep, angle = member.rpartition('_')
    if member_case in sealed or case in sealed:
        audit['sealed_attempted'] += 1
        raise PermissionError(f'Sealed Cp access blocked: {member}')
    if not sep or member_case != case or case not in allowed or angle not in {f'{a:03d}.npy' for a in WINDS}:
        raise PermissionError(f'Not an allowlisted development Cp member: {member}')
    with archive.open(member, 'r') as f:
        audit['dev_opened'] += 1
        arr = np.load(io.BytesIO(f.read()), allow_pickle=False)
        audit['dev_decoded'] += 1
    return arr


def load_development(coords, stats, audit, fixture=False):
    # Classify EVERY building from metadata before opening the archive or its Cp members.
    grouped = defaultdict(list)
    with open(coords, newline='') as f:
        for row in csv.DictReader(f):
            if row['lib'] == 'noeaves' and row['face_type'] == 'ROOF':
                grouped[row['case']].append(row)
    sealed, allowed = set(), set()
    for case, rows in grouped.items():
        heights = {float(r['H0']) for r in rows}
        if len(heights) != 1 or not np.isfinite(next(iter(heights))):
            raise ValueError(f'Invalid or mixed H0 metadata for {case}')
        (sealed if heights == {12.0} else allowed).add(case)
    expected = (9, 3) if fixture else (87, 29)
    if (len(allowed), len(sealed)) != expected:
        raise ValueError(f'Unexpected development/sealed split: {len(allowed)}/{len(sealed)}')
    # Whole-file hash hashes opaque compressed bytes; no sealed member is opened or decoded.
    checksum = gate0.sha256(stats)
    if not fixture and checksum != STATS_HASH:
        raise ValueError('Statistics archive hash mismatch')
    winds = (0,) if fixture else WINDS
    data = {}
    with zipfile.ZipFile(stats) as archive:
        for case in sorted(allowed):
            rows = grouped[case]
            taps = np.array([int(r['tap'])-1 for r in rows])
            points = np.array([[float(r['u']), float(r['v'])] for r in rows])
            geom = np.array([float(rows[0][k]) for k in ('pitch','H0','D')])
            for angle in winds:
                key = f'{case}_{angle:03d}.npy'
                arr = read_cp_member(archive,key,case,sealed,allowed,audit)
                if arr.ndim != 2 or arr.shape[0] != 4 or taps.min() < 0 or taps.max() >= arr.shape[1]:
                    raise ValueError(f'Invalid Cp array {key}: {arr.shape}')
                y = arr[0,taps].astype(float)
                if not np.all(np.isfinite(y)):
                    raise ValueError(f'Nonfinite Cp in {key}')
                data[case,angle] = dict(points=points,y=y,geom=geom,roof=rows[0]['roof'])
    return data, checksum


def encode(raw, n_roof):
    raw = np.atleast_2d(np.asarray(raw,float))
    codes = raw[:,0].astype(int)
    if raw.shape[1] != 7 or np.any(codes != raw[:,0]) or np.any((codes < 0) | (codes >= n_roof)):
        raise ValueError('Invalid seven-feature input or roof type')
    return np.column_stack([np.eye(n_roof)[codes],raw[:,1:]])


def features(keys,data,roofs):
    raw,y=gate0.features(keys,data,roofs)
    return encode(raw,len(roofs)),y


def to_groups(values,n_roof):
    values=np.asarray(values)
    return np.concatenate([values[...,:n_roof].sum(axis=-1,keepdims=True),values[...,n_roof:]],axis=-1)


def roof_codes(x,n_roof):
    cols = np.asarray(x)[:,:n_roof]
    codes = cols.argmax(axis=1)
    if not np.array_equal(cols,np.eye(n_roof)[codes]):
        raise ValueError('Roof-type columns are not valid one-hot vectors')
    return codes


MASKS=np.arange(128)
BITS=((MASKS[:,None]>>np.arange(7)) & 1).astype(bool)
ABSENT = [MASKS[~BITS[:,j]] for j in range(7)]
SHAP_WEIGHTS = [np.array([1./(7*math.comb(6,int(m).bit_count())) for m in ids]) for ids in ABSENT]


def exact_shap(model,x,background,n_roof,deadline=math.inf):
    """Enumerate 128 coalitions; the whole one-hot block is one semantic feature."""
    x=np.asarray(x,float); background=np.asarray(background,float)
    if x.ndim!=2 or x.shape[1]!=n_roof+6 or background.shape!=(1000,n_roof+6):
        raise ValueError('Expected encoded 7 features and exactly 1000 background rows')
    roof_codes(x,n_roof); roof_codes(background,n_roof)
    bits=BITS[:,[0]*n_roof+list(range(1,7))]
    out=np.empty((len(x),7))
    for i in range(0,len(x),4):
        bounded(deadline)
        pts=x[i:i+4]
        state=np.where(bits[None,:,None,:],pts[:,None,None,:],background[None,None,:,:])
        values=predict(model,state.reshape(-1,x.shape[1])).reshape(len(pts),128,1000).mean(axis=-1)
        for j,ids in enumerate(ABSENT):
            # Take differences before weighting so an unused feature stays exactly zero.
            out[i:i+len(pts),j]=(values[:,ids | (1<<j)]-values[:,ids])@SHAP_WEIGHTS[j]
    return out


class Translated:
    def __init__(self,model,delta):
        self.model=model
        self.delta=delta

    def predict(self,x):
        return predict(self.model,x-self.delta)


def semantic_index(encoded,n_roof):
    return 0 if encoded<n_roof else encoded-n_roof+1


def tree_path_shap(model,x,n_roof,deadline):
    """Exact path-dependent TreeSHAP game on seven grouped inputs."""
    x=np.asarray(x,float)
    roof_codes(x,n_roof)
    if np.any(model.is_categorical_) if model.is_categorical_ is not None else False:
        raise ValueError('GBM categorical splits are unsupported; expected numeric one-hot')
    result=np.empty((len(x),7))
    for i in range(0,len(x),16):
        bounded(deadline)
        p=x[i:i+16]
        values=np.full((len(p),128),float(np.ravel(model._baseline_prediction)[0]))
        for iteration in model._predictors:
            nodes=iteration[0].nodes
            def walk(idx,weight):
                row=nodes[idx]
                if row['is_leaf']:
                    values[:]+=row['value']*weight
                    return
                col=int(row['feature_idx']); left=int(row['left']); right=int(row['right'])
                cover=float(nodes[left]['count'])/float(row['count'])
                go=np.where(np.isnan(p[:,col]),bool(row['missing_go_to_left']),p[:,col]<=row['num_threshold'])
                factor=np.where(BITS[:,semantic_index(col,n_roof)][None,:],go[:,None],cover)
                walk(left,weight*factor)
                walk(right,weight*(1-factor))
            walk(0,1.)
        np.testing.assert_allclose(values[:,-1],predict(model,p),rtol=1e-9,atol=1e-9)
        for j,ids in enumerate(ABSENT):
            result[i:i+len(p),j]=(values[:,ids | (1<<j)]-values[:,ids])@SHAP_WEIGHTS[j]
        np.testing.assert_allclose(result[i:i+len(p)].sum(axis=1),values[:,-1]-values[:,0],atol=1e-9)
    return result


def summarize_background(background,n_roof,deadline):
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
    return sum(m.convergence_warning_count_ for m in models_)

def fresh_model(kind,seed,fixture):
    model=models(seed)[kind]
    if fixture:
        if kind=='gbm':
            model.set_params(max_iter=4,min_samples_leaf=2,max_leaf_nodes=5,early_stopping=False)
        else:
            model.set_params(mlpregressor__max_iter=8, mlpregressor__n_iter_no_change=3)
    return model


def fit_ensembles(keys,data,roofs,deadline,fixture,store,prefix):
    x,y=features(keys,data,roofs)
    groups=[k[0] for k in keys]
    candidates = ({'max_iter':4,'max_leaf_nodes':5,'min_samples_leaf':2,'learning_rate':.08},) if fixture else GBM_GRID
    grids={'gbm':candidates,'mlp':tuple({'mlpregressor__alpha':a} for a in (1e-4,1e-3,1e-2))}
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
    return ensemble,tuning

def ensemble_predict(models_,x):
    return np.mean([predict(model,x) for model in models_],axis=0)


def stage0(data,roofs,deadline,fixture,store):
    keys=sorted(data); groups=[k[0] for k in keys]; rows=[]
    def evaluate(fold,tri,tei):
        bounded(deadline)
        tr=[keys[i] for i in tri]; te=[keys[i] for i in tei]
        xt,yt=features(te,data,roofs)
        fitted,tuning=fit_ensembles(tr,data,roofs,deadline,fixture,store,f"fold_{fold:02d}")
        pred={k:ensemble_predict(ms,xt) for k,ms in fitted.items()}
        for mode in ('nearest','linear'):
            bounded(deadline)
            pred[mode]=gate0.baseline(te,tr,data,mode)
        n=len(yt); sse={k:float(np.sum((v-yt)**2)) for k,v in pred.items()}
        row={'fold':fold,'test_buildings':sorted(set(k[0] for k in te)),
             'n_points':n,'rmse':{k:math.sqrt(e/n) for k,e in sse.items()},
             'sse':sse,'inner_tuning':tuning}
        return row,dict(SPATIAL_FALLBACKS)
    for fold,(tri,tei) in enumerate(GroupKFold(n_splits=5).split(keys,groups=groups)):
        row, fallbacks=store.once(f'fold_{fold:02d}_result',lambda:evaluate(fold,tri,tei))
        SPATIAL_FALLBACKS.update(fallbacks)
        rows.append(row)
        if fold == 0 and store.write_root is not None:
            tr = [keys[i] for i in tri]
            first_fold_write_probe(data,roofs,tr,deadline,fixture,store)
    n=sum(r['n_points'] for r in rows)
    pooled={k:math.sqrt(sum(r['sse'][k] for r in rows)/n) for k in rows[0]['sse']}
    passed={k:all(pooled[k]<=.9*pooled[b] for b in ('nearest','linear')) for k in ('mlp','gbm')}
    return dict(status='done',folds=rows,pooled_rmse=pooled,pass_models=passed,
                threshold='ensemble pooled RMSE <= 0.9 * each baseline',**{'pass':all(passed.values())})


def first_fold_write_probe(data,roofs,tr,deadline,fixture,store):
    """Disk-only diagnostic. No diagnostic attribution enters any science gate."""
    receipt = store.path/'first_fold_write_projection.json'
    if receipt.exists():
        info = json.loads(receipt.read_bytes())
    else:
        paths = sorted(store.path.glob('fold_00_fit_*.pkl.gz'))
        if len(paths) != 2 * len(SEEDS):
            raise GuardStop('first-fold model checkpoint sample incomplete')
        x,_ = features(tr,data,roofs)
        ids = np.random.default_rng(SEED).choice(len(x),1000,replace=fixture)
        probes = draw(make_probe(data,roofs))
        if not probes or (not fixture and len(probes) != 63):
            raise GuardStop('first-fold disk probe requires all 63 regions')
        panel = np.stack([probes[k] for k in sorted(probes)])
        points = panel.reshape(-1,x.shape[1])
        attr_sizes = []
        for kind in ('gbm','mlp'):
            sample = store.path/f'fold_00_fit_{kind}_00.pkl.gz'
            model = pickle.loads(gzip.decompress(sample.read_bytes()))['value']
            values = exact_shap(model,points,x[ids],len(roofs),deadline).reshape(len(panel),3,7)
            payload = gzip.compress(pickle.dumps(dict(value=values,access=dict(store.audit)),protocol=5),mtime=0)
            attr_sizes.append(len(payload))
        model_sizes = [p.stat().st_size for p in paths]
        # Existing non-model bytes are charged in full. Reserve 32 MB for remaining
        # results/logs/metadata, plus one largest observed model/attribution atomic write.
        attempt_bytes = sum(p.stat().st_size for p in store.path.parent.rglob('*') if p.is_file())
        other = max(0,attempt_bytes-sum(model_sizes)) + 32_000_000 + max(model_sizes+attr_sizes)
        estimate = math.ceil(140*sum(model_sizes)/len(model_sizes)) + math.ceil(140*sum(attr_sizes)/len(attr_sizes)) + other
        info = dict(model_sample_bytes=model_sizes,attribution_sample_bytes=attr_sizes,
                    other_and_transient_reserve_bytes=other,projected_new_bytes=estimate,
                    model_count=140,attribution_count=140,limit_bytes=900_000_000)
        payload = json_bytes(info)
        store.check_write(len(payload))
        atomic_write(receipt,payload)
    if info['projected_new_bytes'] > info['limit_bytes']:
        raise GuardStop(f"first-fold projected write {info['projected_new_bytes']} > 900000000 B")


def flat_rank(a,b):
    a=np.asarray(a).ravel(); b=np.asarray(b).ravel()
    if np.ptp(a)<=1e-13 or np.ptp(b)<=1e-13:
        return None
    r=float(spearmanr(a,b).statistic)
    return r if math.isfinite(r) else None


def scores(a,b,regions):
    if a.shape != (len(regions),7) or b.shape != a.shape:
        raise ValueError('Region attribution shape mismatch')
    rows={str(k):rank_metric(v,w) for k,v,w in zip(regions,a,b)}
    n=sum(row['pass'] for row in rows.values())
    return dict(n_regions=len(rows),n_pass=n,n_failed=len(rows)-n,per_region=rows,
                **{'pass':bool(rows) and n==len(rows)})


def across_seeds(arr,regions):
    pairs=[]
    for i,j in itertools.combinations(range(len(SEEDS)),2):
        metric=scores(arr[i],arr[j],regions)
        pairs.append(dict(seeds=[SEEDS[i],SEEDS[j]],n_failed=metric['n_failed']))
    count=[i['n_failed'] for i in pairs]
    return dict(pairs=pairs,min=min(count),median=float(np.median(count)),max=max(count),
                histogram={str(v):count.count(v) for v in sorted(set(count))})


def remove_feature(models_,x,feature,train,roof_count):
    if feature:
        adjusted=x.copy(); col=roof_count+feature-1
        adjusted[:,col]=train[:,col].mean()
        return ensemble_predict(models_,adjusted)
    # Replace categorical input by the empirical training marginal over valid types;
    # do not feed a fractional one-hot vector to the model.
    out=np.zeros(len(x)); adjusted=x.copy()
    for j,p in enumerate(train[:,:roof_count].mean(axis=0)):
        adjusted[:,:roof_count]=np.eye(roof_count)[j]
        out+=p*ensemble_predict(models_,adjusted)
    return out


def run(coords,stats,out,soft_seconds,fixture=False,stage_dir=None,write_root=None):
    coords,stats,out=Path(coords),Path(stats),Path(out)
    stage_dir=Path(stage_dir) if stage_dir is not None else out.parent/'stage'
    write_root=Path(write_root).resolve() if write_root is not None else None
    if write_root is not None and any(not p.resolve().is_relative_to(write_root) for p in (stage_dir,out)):
        raise ValueError('Outputs and checkpoints must stay under the write-capped root')
    audit=new_audit()
    identity=dict(format=1,code=gate0.sha256(__file__),gate0=gate0.sha256(gate0.__file__),
                  coords=gate0.sha256(coords),stats=gate0.sha256(stats),output=str(out.resolve()),
                  fixture=fixture,python=platform.python_version(),machine=platform.machine(),
                  packages={k:version(k) for k in ('numpy','scipy','scikit-learn')},
                  threads={k:os.environ.get(k) for k in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS',
                           'MKL_NUM_THREADS','NUMEXPR_NUM_THREADS','BLIS_NUM_THREADS')})
    if not fixture and identity['stats']!=STATS_HASH:
        raise ValueError('Statistics archive hash mismatch')
    store=StageStore(stage_dir,identity,audit,write_root)
    with store.locked():
        # Register after lock/identity checks so a stop never clobbers a different run.
        saved={sig:signal.getsignal(sig) for sig in (signal.SIGTERM,signal.SIGINT)}
        def handle(sig,_frame):
            # Allow a single controlled unwind and durable receipt, not reentrant writes.
            for s in saved:
                signal.signal(s,signal.SIG_IGN)
            raise GuardStop(f'signal {signal.Signals(sig).name}')
        try:
            for sig in saved:
                signal.signal(sig,handle)
            out.mkdir(parents=True,exist_ok=True)
            if (out/'gates_v7.json').is_file():
                result=json.loads((out/'gates_v7.json').read_bytes())
                for key,field in (('predictions','path'),('attribution_npz','path')):
                    meta=result.get(key,{})
                    if 'sha256' in meta:
                        p=Path(meta[field]) if key=='predictions' else out/meta[field]
                        if gate0.sha256(p)!=meta['sha256']:
                            raise ValueError(f'Final artifact hash mismatch: {p}')
                store.progress('finished')
                return result
            return run_stages(coords,stats,out,soft_seconds,fixture,store)
        except Deadline as exc:
            store.progress('interrupted',str(exc))
            raise
        except Exception as exc:
            store.progress('error',repr(exc))
            raise
        finally:
            for sig,handler in saved.items():
                signal.signal(sig,handler)


def run_stages(coords,stats,out,soft_seconds,fixture,store):
    for k in SPATIAL_FALLBACKS:
        SPATIAL_FALLBACKS[k]=0
    audit=store.audit
    deadline=time.monotonic()+soft_seconds
    stages=('gate0','gate1','gate2','gate2b','predictions')
    results={k:{'status':'not_started'} for k in stages}
    results.update(source='synthetic fixture (software test only)' if fixture else SOURCE,
                   synthetic_fixture=fixture,access=audit,spatial_fallbacks=SPATIAL_FALLBACKS,
                   config=dict(seeds=list(SEEDS),features=list(FEATURES),
                               shap='mean across models per probe, then signed median of three distinct buildings per region; 128 coalitions x 1000 background rows; roof one-hot block grouped',
                               method=dict(gbm='grouped path-dependent TreeSHAP (exact coalition enumeration)', mlp='grouped KernelSHAP: nsamples=256, all 126 interior masks, weighted k-means 100 centers with roof one-hot projected'),
                               versions={k:version(k) for k in ('numpy','scipy','scikit-learn')}))

    def finish(verdict):
        results['verdict']=verdict
        for k in stages:
            if results[k]['status']=='not_started':
                results[k]={'status':'not_judged','reason':verdict}
        payload=json_bytes(results)
        store.check_write(len(payload))
        atomic_write(out/'gates_v7.json',payload)
        store.progress('finished')
        return results

    data,stats_hash=store.once('development',lambda:load_development(coords,stats,audit,fixture))
    results['config']['source_hashes']=dict(coords=gate0.sha256(coords),stats=stats_hash,
                                             gate0=gate0.sha256(gate0.__file__))
    roofs=sorted({v['roof'] for v in data.values()}); r=len(roofs)
    results['config']['roof_onehot_order']=roofs
    def calculate_gate0():
        result=stage0(data,roofs,deadline,fixture,store)
        return result,dict(SPATIAL_FALLBACKS)
    results['gate0'],fallbacks=store.once('gate0',calculate_gate0)
    SPATIAL_FALLBACKS.update(fallbacks)
    results['convergence_warnings']={
        'outer_tuning_mlp':sum(c['convergence_warnings'] for fold in results['gate0']['folds']
                               for c in fold['inner_tuning']['mlp']['candidates']),
        'outer_ensemble_mlp':sum(fold['inner_tuning']['mlp']['ensemble_convergence_warnings']
                                for fold in results['gate0']['folds'])}
    if not results['gate0']['pass'] and not fixture:
        return finish('不判（关0不过）')
    keys=sorted(data); x,y=features(keys,data,roofs)
    fitted,results['full_dev_inner_tuning']=fit_ensembles(keys,data,roofs,deadline,fixture,store,"dev")
    mlp_tune=results['full_dev_inner_tuning']['mlp']
    results['convergence_warnings'].update(dev_tuning_mlp=sum(c['convergence_warnings'] for c in mlp_tune['candidates']),
        dev_ensemble_mlp=mlp_tune['ensemble_convergence_warnings'])
    probes=draw(make_probe(data,roofs)); regions=sorted(probes)
    expected=set(itertools.product(WINDS,range(3),range(3)))
    if not fixture and set(regions)!=expected:
        raise ValueError(f'Expected all 63 regions with 3 development probes; missing {sorted(expected-set(regions))}')
    panel=np.stack([probes[k] for k in regions]); flat=panel.reshape(-1,x.shape[1])

    ids=np.random.default_rng(SEED).choice(len(x),2000,replace=False) if not fixture else \
        np.concatenate([np.random.default_rng(SEED+i).choice(idx,1000,replace=True)
                        for i,idx in enumerate(np.array_split(np.random.default_rng(SEED).permutation(len(x)),2))])
    if np.intersect1d(ids[:1000],ids[1000:]).size:
        raise ValueError('Overlapping background row indices')
    background,alternate=x[ids[:1000]],x[ids[1000:]]
    results['config']['background_rows_each']=1000
    results['config']['background_row_overlap']=0

    def vectors(key,ms,pts=flat,back=background):
        return np.stack([store.once(f'{key}_{i:02d}',
            lambda:exact_shap(m,pts,back,r,deadline).reshape(len(regions),3,7)) for i,m in enumerate(ms)])

    def aggregate(arr):
        return np.median(arr.mean(axis=0),axis=1)

    p=x[np.random.default_rng(SEED+1).choice(len(x),30,replace=False)]
    def ridge_check():
        ridge=Ridge(alpha=1.).fit(x,y)
        shap_expected=to_groups((p-background.mean(axis=0))*ridge.coef_,r)
        shap_actual=exact_shap(ridge,p,background,r,deadline)
        shap_err=float(np.max(np.abs(shap_expected-shap_actual)))
        shap_r=flat_rank(shap_expected,shap_actual)
        if shap_err>1e-9:
            raise ValueError(f'Ridge exact Shapley known-answer mismatch: {shap_err}')
        return shap_err,shap_r
    shap_err,shap_r=store.once('gate1_ridge',ridge_check)
    components={'1a':bool(shap_r is not None and shap_r>=.95)}
    per_model={}
    raw_maps={}
    shift=np.r_[np.zeros(r),np.full(6,.25)]
    def fit_randomized(kind,seed):
        bounded(deadline)
        model=fresh_model(kind,seed,fixture)
        model.set_params(**results['full_dev_inner_tuning'][kind]['selected']['params'])
        labels=np.random.default_rng(seed+17001).permutation(y)
        return fit_counted(model,x,labels)

    def check_proxy(kind,ms,ref):
        randomized=[store.once(f'random_fit_{kind}_{i:02d}',lambda:fit_randomized(kind,seed))
                    for i,seed in enumerate(SEEDS)]
        random_r=flat_rank(ref,aggregate(vectors(f'random_shap_{kind}',randomized)))
        changes=[]; control=[]
        for i,(point,attr) in enumerate(zip(panel,ref)):
            bounded(deadline)
            old=ensemble_predict(ms,point).mean()
            deltas=[abs(remove_feature(ms,point,k,x,r).mean()-old) for k in range(7)]
            changes.append(deltas[np.argmax(np.abs(attr))])
            control.append(np.asarray(deltas)[np.random.default_rng(SEED+i+1).choice(7,100,replace=True)])
        delta=float(np.median(changes)); null95=float(np.percentile(np.median(control,axis=0),95))
        shifted=[Translated(m,shift) for m in ms]
        invariant=np.allclose(ensemble_predict(ms,p),ensemble_predict(shifted,p+shift),rtol=1e-8,atol=1e-8)
        shift_r=flat_rank(ref,aggregate(vectors(f'shift_{kind}',shifted,flat+shift,background+shift)))
        passed={'1b':bool(random_r is not None and random_r<=.5),'1c':delta>=null95,
                '1d':bool(invariant and shift_r is not None and shift_r>=.9)}
        return dict(randomized_labels_spearman=random_r,deletion_change=delta,
                    random_deletion_p95=null95,input_shift_output_invariant=bool(invariant),
                    input_shift_spearman=shift_r,pass_components=passed, randomized_fit_convergence_warnings=convergence_count(randomized))

    for kind,ms in fitted.items():
        raw=raw_maps[kind]=vectors(f'ref_{kind}',ms)
        ref=aggregate(raw)
        per_model[kind]=store.once(f'gate1_{kind}',lambda:check_proxy(kind,ms,ref))
    results['convergence_warnings']['randomized_mlp']=per_model['mlp']['randomized_fit_convergence_warnings']
    for label in ('1b','1c','1d'):
        components[label]=all(v['pass_components'][label] for v in per_model.values())
    results['gate1']=store.once('gate1',lambda:dict(status='done',ridge_shap_spearman=shap_r,
                          ridge_exact_max_abs_error=shap_err,models=per_model,pass_components=components,
                          **{'pass':all(components.values())}))
    noise=flat.copy(); noise[:,r:]+=np.random.default_rng(SEED+3).normal(0,.01*x[:,r:].std(axis=0),noise[:,r:].shape)
    arrays={'regions':np.array(regions,dtype=int),'features':np.array(FEATURES),'seeds':np.array(SEEDS)}
    gate2={k:{} for k in ('noise_floor_same_checkpoint','background','input_noise_1pct','seed_groups','method')}
    results['single_model_cross_seed']={}
    summary=store.once('kernel_background',lambda:summarize_background(background,r,deadline))
    results['method_vs_exact_nine_regions']={}
    diagnostic_idx=np.linspace(0,len(regions)-1,min(9,len(regions)),dtype=int)
    def alternate_method(kind,ms):
        method_fn=tree_path_shap if kind=='gbm' else lambda m,p,r,d:kernel_shap(m,p,summary,r,d)
        return aggregate(np.stack([store.once(f'method_{kind}_{i:02d}',
            lambda:method_fn(m,flat,r,deadline).reshape(len(regions),3,7)) for i,m in enumerate(ms)]))

    for kind,ms in fitted.items():
        raw=raw_maps[kind]
        single=np.median(raw,axis=2)
        avg=aggregate(raw)
        first,last=aggregate(raw[:5]),aggregate(raw[5:])
        tasks=[('noise_floor_same_checkpoint','repeat_shap',avg,lambda:aggregate(vectors(f'repeat_{kind}',ms))),
               ('background','alt_background_shap',avg,lambda:aggregate(vectors(f'alt_{kind}',ms,flat,alternate))),
               ('input_noise_1pct','noisy_shap',avg,lambda:aggregate(vectors(f'noise_{kind}',ms,noise))),
               ('seed_groups','group2_shap',first,lambda:last),
               ('method','alternate_method',avg,lambda:alternate_method(kind,ms))]
        for label,suffix,reference,compute in tasks:
            def compare():
                comparison=compute()
                return comparison,scores(reference,comparison,regions)
            arrays[f'{kind}_{suffix}'],gate2[label][kind]=store.once(f'gate2_{label}_{kind}',compare)
        other=arrays[f'{kind}_alternate_method']
        diff=other[diagnostic_idx]-avg[diagnostic_idx]
        results['method_vs_exact_nine_regions'][kind]=dict(n_regions=len(diagnostic_idx),
            regions=[list(regions[i]) for i in diagnostic_idx],
            mae=float(np.abs(diff).mean()),rmse=float(np.sqrt(np.mean(diff**2))),
            max_abs=float(np.abs(diff).max()),
            per_region=[dict(region=list(regions[i]),mae=float(np.abs(d).mean()),
                             rmse=float(np.sqrt(np.mean(d**2))),max_abs=float(np.abs(d).max()))
                        for i,d in zip(diagnostic_idx,diff)])
        # Retain deterministic NPZ member order.
        ordered=dict(probe_shap=raw,single_shap=single,ensemble_shap=avg,
                     repeat_shap=arrays.pop(f'{kind}_repeat_shap'),
                     alt_background_shap=arrays.pop(f'{kind}_alt_background_shap'),
                     noisy_shap=arrays.pop(f'{kind}_noisy_shap'),group1_shap=first,
                     group2_shap=arrays.pop(f'{kind}_group2_shap'),
                     alternate_method=arrays.pop(f'{kind}_alternate_method'))
        for label,arr in ordered.items():
            arrays[f'{kind}_{label}']=arr
        results['single_model_cross_seed'][kind]=store.once(f'cross_seed_{kind}',lambda:across_seeds(single,regions))
        results['single_model_cross_seed'][kind]['ensemble_groups_n_failed']=gate2['seed_groups'][kind]['n_failed']
    gate2['pass']=all(v['pass'] for group in gate2.values() for v in group.values())
    gate2['status']='done'
    results['gate2']=store.once('gate2',lambda:gate2)
    npz=out/'attr_signed_regions.npz'
    buffer=io.BytesIO()
    np.savez_compressed(buffer,**arrays)
    payload=buffer.getvalue()
    store.check_write(len(payload))
    atomic_write(npz,payload)
    results['attribution_npz']=dict(path=npz.name,sha256=gate0.sha256(npz))
    ref=arrays['mlp_ensemble_shap']
    gbm=arrays['gbm_ensemble_shap']
    results['gate2b']=store.once('gate2b',lambda:dict(scores(ref,gbm,regions),status='done'))
    floor=all(v['pass'] for v in gate2['noise_floor_same_checkpoint'].values())
    if not fixture and not floor:
        return finish('不判（同集成重算分辨力不足）')
    if not fixture and not all(results[k]['pass'] for k in ('gate1','gate2','gate2b')):
        return finish('放弃（限本配置）')
    bounded(deadline)
    results['predictions']=store.once('predictions',lambda:freeze_predictions(coords,fitted['mlp'],roofs,dict(zip(regions,ref)),dict(zip(regions,gbm)),probes,out,12 if fixture else 116,store))
    if gate0.sha256(out/'predictions_frozen.csv')!=results['predictions']['sha256']:
        raise ValueError('Frozen predictions hash mismatch')
    return finish('合成流程测试（非科学判定）' if fixture else '预测已写定，关3待Lead核验；未开封存组')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--coords',required=True)
    parser.add_argument('--stats',required=True)
    parser.add_argument('--out',required=True)
    parser.add_argument('--soft-seconds',required=True,type=int)
    parser.add_argument('--stage-dir',help='Private, trusted stage directory; defaults to sibling stage/')
    parser.add_argument('--write-root',help='Enforce 1 GB total with reserve for stop/receipt metadata')
    args=parser.parse_args()
    try:
        run(args.coords,args.stats,args.out,args.soft_seconds,stage_dir=args.stage_dir,write_root=args.write_root)
    except Deadline as exc:
        print(f'Resumable stop: {exc}',file=sys.stderr,flush=True)
        sys.exit(75 if isinstance(exc,GuardStop) else 124)
