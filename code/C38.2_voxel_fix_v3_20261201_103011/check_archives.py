"""Read only retained geometry proxies and registration receipts; no velocity sampling."""
from replay_fixed import *
from run_v2 import cases
from run_v3 import runs, fmt

r=ROOT/'voxfix_rerun_20261130_0837'
for p in sorted(r.glob('**/*_result.zip')):
    if any(x.startswith('dry_') for x in p.parts):continue
    with zipfile.ZipFile(p) as z:
        if 'production_registration.json' not in z.namelist():continue
        d=json.loads(z.read('production_registration.json'))
        print('archived_registration',p.relative_to(ROOT),d.get('status','not tagged'),d['selected_offset_xy_m'],d.get('maxima_xy_m',d.get('max_iou_candidates_xy_m')),flush=True)

def bounds(a):
    y,x=np.where(a)
    return [int(x.min()),int(x.max()),int(y.min()),int(y.max())] if len(x) else []


with gzip.open(OUT/'ARCHIVED_LEGACY_XY.csv.gz','xt',newline='') as f:
    w=csv.writer(f);w.writerow(['case','k','z_m','axis','transverse_index','legacy_replay','legacy_archive','v3'])
    for name,v,dims,o,dx,g in cases():
        if name not in {'CaseA_dx2','CaseA_dx4','CaseE','BG_1H','BG_3H','CaseD'}:continue
        pre,_=ray_mask(v,dims,dx); m,_=fixed_mask(transformed(v,dims,dx),dims,name)
        if name.startswith('CaseA'):
            p=ROOT/'caseA_fields_dx2_4_10/out_3697242'/f'dx{int(dx)}_fluid.npy.gz'
            md=json.loads((p.parent/'meta.json').read_text())[f'dx{int(dx)}'];assert hashlib.sha256(p.read_bytes()).hexdigest()==md['quantities']['fluid']['sha256']
            with gzip.open(p,'rb') as h:s=np.load(h,allow_pickle=False)<=.5
            assert s.shape==tuple(reversed(dims)); planes=enumerate(s)
        elif name=='CaseE':
            p=ROOT/'R21.4a_T5_caseE_WM_retry2/evidence/E_s102_off_thin.npz'
            with np.load(p) as q:
                k0=json.loads(q['metadata'].item())['k_start']; planes=enumerate(q['fluid']<=.5,k0)
        else:
            d,ar={'BG_1H':('BG_1H_v4_20261115_1050','BG_1H_v4'),'BG_3H':('BG_3H_v4_20261115_1050','BG_3H_v4'),'CaseD':('CaseD_v3_20261115_1001','caseD')}[name]
            p=ROOT/'C38.2_caseD_bg'/d/(ar+'_result.zip');_,_,_,s,_=archive(p);planes=sorted(s.items())
        stats=[]
        for k,a in planes:
            if k>=len(m) or o[2]+k*dx<=g:continue
            b,c=pre[k],m[k];xp=int((a!=b).sum());xv=int((a!=c).sum());stats.append((k,xp,xv,int(a.sum()),int(b.sum()),int(c.sum()),bounds(a),bounds(b),bounds(c)))
            if not (a.any() or b.any() or c.any()):continue
            for axis in 'xy':
                aa,bb,cc=[runs(j if axis=='x' else j.T) for j in (a,b,c)]
                for t in sorted(aa.keys()|bb.keys()|cc.keys()): w.writerow((name,k,o[2]+k*dx,axis,t,fmt(bb.get(t,[])),fmt(aa.get(t,[])),fmt(cc.get(t,[]))))
        print('archive',name,p.relative_to(ROOT),'sha256',hashlib.sha256(p.read_bytes()).hexdigest(),'planes',len(stats),'legacy_replay_xor',sum(i[1] for i in stats),'v3_xor',sum(i[2] for i in stats),'first_nonempty',next((i for i in stats if i[3]),None),'last_nonempty',next((i for i in stats[::-1] if i[3]),None),flush=True)
        if name.startswith('CaseA'):
            print('top_indices',name,[max(k for k,*r in stats if r[j]) for j in (2,3,4)],flush=True)
            for j in (int(350/dx),int(350/dx)+1):
                x=j+2; print('sample_z',name,x,j,[np.flatnonzero(a[:,j,x]).tolist() for a in (s,pre,m)],flush=True)
            del s
        del pre,m
