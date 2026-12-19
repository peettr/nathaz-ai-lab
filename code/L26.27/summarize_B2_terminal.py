import json, math, pathlib, re, statistics
r=pathlib.Path('/groups/kareem/[用户]/L26_27_CUDSS_20261127/d1/stage_B2')
def vals(p):
    rows=[[float(x) for x in line.split()] for line in p.read_text().splitlines() if line.strip()]
    return rows[-50:]
def metrics(a,b):
    assert len(a)==len(b)==50 and all(math.isfinite(x) for x in a+b)
    pa=max(map(abs,a)); pb=max(map(abs,b)); scale=max(pa,pb)
    return dict(peak_umf=pa,peak_sparse=pb,peak_relative_difference=abs(pa-pb)/scale if scale else None,nrmse=math.sqrt(sum((x-y)**2 for x,y in zip(a,b))/len(a))/scale if scale else None, max_point_diff=max(abs(x-y) for x,y in zip(a,b)))
def read_series(s):
    story=vals(r/f'Model1_{s}/storyx.txt'); shear=vals(r/f'Model1_{s}/base_shear.txt')
    assert all(len(row)>1 for row in story+shear)
    return dict(top=[x[1] for x in story], shear=[sum(x[1:]) for x in shear],time_story=[x[0] for x in story],time_shear=[x[0] for x in shear])
u=read_series('umf'); s=read_series('sparse')
assert u['time_story']==s['time_story'] and u['time_shear']==s['time_shear']
logs={k:(r/f'coarse_{k}.log').read_text() for k in ('umf','sparse')}
step={k:[(int(i),int(n),float(v)) for i,n,v in re.findall(r'D1_STEP_ITER index=(\d+) count=(\d+) u=\s*([+-]?[0-9.eE+-]+)',text)] for k,text in logs.items()}
assert all(len(v)==50 and [x[0] for x in v]==list(range(1,51)) for v in step.values())
result={'job_exit':(r/'run.exitcode').read_text().strip(),'status':(r/'status.txt').read_text().splitlines(),'coarse':{'top_x':metrics(u['top'],s['top']),'base_shear_x':metrics(u['shear'],s['shear']),'steps':{k:len(v) for k,v in step.items()},'mean_iterations':{k:statistics.mean(x[1] for x in v) for k,v in step.items()},'last_step_node_8804':{k:v[-1][2] for k,v in step.items()},'dynamic_wall_seconds':{k:float(re.search(r'D0_DYNAMIC_WALL_S ([0-9.]+)',text).group(1)) for k,text in logs.items()}}}
# Constraint inventory only, no raw third-party model details in output.
files=[r/'Model2_lagrange/rigiddigram.tcl',r/'Model2_lagrange/opensees.tcl']
masters=set(); slaves=set(); equal=set(); rigid_count=0; equal_count=0
for f in files:
    for line in f.open(errors='replace'):
        line=line.strip()
        if line.startswith('rigidDiaphragm '):
            t=line.split()
            if len(t)>3:
                rigid_count+=1;masters.add(t[2]);slaves.update(t[3:])
        elif line.startswith('equalDOF '):
            t=line.split()
            if len(t)>3:
                equal_count+=1;equal.update(t[1:3])
result['fine_constraint_inventory']={'rigid_diaph_count':rigid_count,'equal_dof_count':equal_count,'master_slave_overlap_count':len(masters&slaves),'equal_rigid_node_overlap_count':len(equal&(masters|slaves)),'note':'overlap is a candidate only, not proof of a zero pivot or permission to fix'}
print(json.dumps(result,ensure_ascii=False,indent=2))
