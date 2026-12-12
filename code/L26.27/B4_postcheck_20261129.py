import json, math, re, statistics
from pathlib import Path
r=Path('/groups/kareem/[用户]/L26_27_CUDSS_20261127/d1')
def rows(p):
    return [[float(x) for x in line.split()] for line in p.read_text().splitlines() if line.strip()]
def metric(a,b):
    rms=lambda v: math.sqrt(sum(x*x for x in v)/len(v))
    pa=max(map(abs,a));pb=max(map(abs,b))
    return {'n':len(a),'peak_a':pa,'peak_b':pb,'peak_rel':abs(pa-pb)/max(pa,pb),'nrmse_rms_a':rms([x-y for x,y in zip(a,b)])/rms(a),'nrmse_peak':rms([x-y for x,y in zip(a,b)])/max(pa,pb)}
a=rows(r/'stage_B2/Model1_umf/storyx.txt')[-50:]
b=rows(r/'stage_B2/Model1_sparse/storyx.txt')[-50:]
assert len(a)==len(b)==50 and all(abs(x[0]-y[0])<1e-9 for x,y in zip(a,b))
# In original recorder last displacement column is verified roof node 17367.
print('B2_ROOF',json.dumps(metric([x[-1] for x in a],[x[-1] for x in b])))
s=r/'stage_B4'; out={}
for name in ('Model1_umf','Model1_sparse'):
    log=(s/(name+'.log')).read_text()
    steps=[(int(i),int(rc),float(t)) for i,rc,t in re.findall(r'D0_STEP index=(\d+) rc=(-?\d+) wall_s=([0-9.eE+-]+)',log)]
    fib=rows(s/name/'fiber_e1_web_stress_strain.txt')
    # The material is Steel02 E=2e11, one sampled fiber, not global max.
    plastic=[abs(row[2]-row[1]/2e11) for row in fib]
    out[name]={'steps':len(steps),'last_step':steps[-1] if steps else None,'elapsed_step_sum':sum(t for _,_,t in steps),'fiber_rows':len(fib),'fiber_max_abs_plastic_proxy':max(plastic) if plastic else None,'fiber_last_time':fib[-1][0] if fib else None,'timer':(s/('timer_'+name+'.txt')).read_text() if (s/('timer_'+name+'.txt')).exists() else None,'log_success':'B3_TWENTY_STEPS_OK' in log}
print('B4_BRANCHES',json.dumps(out))
print('FINE_DIAG', (s/'Model2_zero_pivot_candidates.json').read_text())
print('B4_STATUS',(s/'status.txt').read_text())
