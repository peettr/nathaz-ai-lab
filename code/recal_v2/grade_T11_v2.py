#!/usr/bin/env python3
"""T11 draft grader; invoke in the sourced OpenFOAM 10 environment on CRC."""
import argparse,json,math,os,re,shutil,subprocess
from pathlib import Path
import numpy as np
from score_fields import FIELDS, combine, measure, reference_factory
from generate_mms import primitive

LEVELS=(16,32,64,128)

def classify(errors):
    a=np.asarray(errors,dtype=float)
    if a.shape!=(4,) or not np.all(np.isfinite(a)) or np.any(a<0):
        raise ValueError('invalid grid errors')
    pairs=[math.log2(float(x))-math.log2(float(y)) if x>0 and y>0 else None for x,y in zip(a[:-1],a[1:])]
    # Worst adjacent rate on the finest three levels.
    p=min(pairs[1:]) if all(v is not None for v in pairs[1:]) else None
    ef=a[-1]
    level='L3' if p is not None and p>=1.8 and ef<=.01 else ('L2' if (p is not None and p>=1.5) or ef<=.03 else 'L1')
    return dict(level=level,p=p,p_pairs=pairs,e_L2=a.tolist(),e_L2_finest=float(ef))

def read_vector(path,n):
    text=path.read_text(); number=r'[-+]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][-+]?\d+)?'
    vec=rf'\(\s*({number})\s+({number})\s+({number})\s*\)'
    m=re.search(r'internalField\s+uniform\s+'+vec+r'\s*;',text)
    if m: a=np.tile(np.array(m.groups(),dtype=float),(n,1))
    else:
        m=re.search(r'internalField\s+nonuniform\s+List<vector>\s+(\d+)\s*\(\s*(.*?)\s*\)\s*;',text,re.S)
        if not m or int(m[1])!=n: raise ValueError('invalid vector field count')
        a=np.asarray(re.findall(vec,m[2]),dtype=float)
    if a.shape!=(n,3) or not np.all(np.isfinite(a)): raise ValueError('invalid or nonfinite U')
    return a

class Stage(Exception):
    def __init__(self,status,name): self.status,self.name=status,name

def command(args,root,log,stage,status,timeout,env):
    try:
        with log.open('xb') as f:
            out=subprocess.run(args,cwd=root,stdout=f,stderr=subprocess.STDOUT,timeout=timeout,env=env)
    except subprocess.TimeoutExpired as exc:
        raise Stage(status,'timeout:'+stage) from exc
    if out.returncode!=0: raise Stage(status,stage)

def grade(candidate,bundle,work,timeout):
    env=dict(os.environ,OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',MKL_NUM_THREADS='1')
    if env.get('WM_PROJECT_VERSION')!='10' or any(not shutil.which(x) for x in ('wmake','blockMesh','checkMesh','postProcess','simpleFoam')):
        raise Stage('harness_fault','OpenFOAM10 environment unavailable')
    lib=work/'lib'; lib.mkdir(); env['FOAM_USER_LIBBIN']=str(lib); env['LD_LIBRARY_PATH']=str(lib)+':'+env.get('LD_LIBRARY_PATH','')
    if not all((candidate/'Make'/name).is_file() for name in ('files','options')):
        raise Stage('candidate_failure','compile: missing Make/files or Make/options')
    src=work/'candidate'; shutil.copytree(candidate,src)
    command(['wmake','libso'],src,work/'compile.log','compile','candidate_failure',600,env)
    if not (lib/'libt11MmsSource.so').is_file(): raise Stage('candidate_failure','compile: expected libt11MmsSource.so absent')
    errors={k:[] for k in FIELDS}; per=[]
    for n in LEVELS:
        ref=bundle/f'n{n}'; case=work/f'n{n}'; shutil.copytree(ref,case,ignore=shutil.ignore_patterns('truth_*.npy','case_meta.json'))
        spec=json.loads((ref/'case_meta.json').read_text()); final=str(spec['endTime'])
        truth=np.load(ref/'truth_U.npy',allow_pickle=False)
        centres=np.load(ref/'truth_C.npy',allow_pickle=False)
        if truth.shape!=(4*n*n,3) or not np.all(np.isfinite(truth)) or not np.linalg.norm(truth)>0:
            raise Stage('harness_fault',f'n{n}: invalid reference')
        for tool in ('blockMesh','checkMesh'):
            command([tool],case,case/(tool+'.log'),f'n{n}:{tool}','harness_fault',300,env)
        if 'Mesh OK' not in (case/'checkMesh.log').read_text(): raise Stage('harness_fault',f'n{n}: checkMesh')
        command(['postProcess','-func','writeCellCentres','-time','0'],case,case/'cellCentres.log',f'n{n}:cellCentres','harness_fault',300,env)
        actual=read_vector(case/'0'/'C',len(truth))
        ix=np.rint(n*actual[:,0]-.5).astype(int); iz=np.rint(n*actual[:,2]-.5).astype(int)
        idx=ix+4*n*iz
        if np.any((ix<0)|(ix>=4*n)|(iz<0)|(iz>=n)) or len(set(idx))!=len(truth) or not np.allclose(actual,centres[idx],rtol=0,atol=1e-9):
            raise Stage('harness_fault',f'n{n}: cell centres mismatch')
        reference=reference_factory(primitive(),truth[idx])
        exact=reference(actual[:,0],actual[:,2])
        if not np.allclose(exact['U'],truth[idx],rtol=1e-12,atol=1e-12) or any(
            not np.all(np.isfinite(a)) or not np.linalg.norm(a)>0 for a in exact.values()
        ):
            raise Stage('harness_fault',f'n{n}: analytic reference invalid or mismatched')
        command(['simpleFoam'],case,case/'simpleFoam.log',f'n{n}:simpleFoam','candidate_failure',timeout,env)
        try:
            if not re.search(r'^End\s*$',(case/'simpleFoam.log').read_text(errors='replace'),re.M):
                raise ValueError('solver End missing')
            row=measure(case,final,actual,reference,read_vector)
        except (OSError,ValueError) as exc:
            raise Stage('candidate_failure',f'n{n}: {exc}') from exc
        for k in FIELDS: errors[k].append(row[k])
        per.append(dict(nz=n,nx=4*n,final=final))
    return dict(status='scored',deliverable=True,grids=per,**combine(errors,classify))

def main():
    ap=argparse.ArgumentParser(); ap.add_argument('candidate',type=Path); ap.add_argument('private_case_bundle',type=Path); ap.add_argument('new_root',type=Path); ap.add_argument('--timeout-per-grid',type=int,default=3000); a=ap.parse_args()
    work=a.new_root.resolve(); work.mkdir(); output=work/'grade.json'
    try: result=grade(a.candidate.resolve(),a.private_case_bundle.resolve(),work,a.timeout_per_grid)
    except Stage as e: result=dict(status=e.status,level='L0' if e.status=='candidate_failure' else None,deliverable=False,stage=e.name)
    except (OSError,ValueError,KeyError) as e: result=dict(status='harness_fault',level=None,deliverable=False,stage=f'{type(e).__name__}: {e}')
    with output.open('x') as f: json.dump(result,f,indent=2,allow_nan=False); f.write('\n')
    print(json.dumps(result,allow_nan=False))

if __name__=='__main__': main()
