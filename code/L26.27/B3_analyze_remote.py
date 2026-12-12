import json, math, re, statistics
from pathlib import Path
R=Path('/groups/kareem/[用户]/L26_27_CUDSS_20261127/d1/stage_B3')
def comparison(a,b):
    peak=lambda x:max(map(abs,x))
    den=max(peak(a),peak(b))
    return {'peak_rel':abs(peak(a)-peak(b))/den if den else None,'nrmse':math.sqrt(sum((x-y)**2 for x,y in zip(a,b))/len(a))/(math.sqrt(sum(x*x for x in a)/len(a)) or 1), 'max_point_rel':max(abs(x-y) for x,y in zip(a,b))/den if den else None}
def trace(path, window):
    rows=[[float(x) for x in l.split()] for l in path.read_text().splitlines() if l.strip()]
    return rows[-window:], {'total_rows':len(rows),'cols':len(rows[0]),'time_start':rows[-window][0],'time_end':rows[-1][0]}
out={'root':str(R),'exit':(R/'run.exitcode').read_text().strip(),'status':(R/'status.txt').read_text()}
for solver in ('umf','sparse'):
    obj=json.loads((R/f'pout_{solver}/E_16s_v3.json').read_text())
    tr=obj.get('d1_trace',[])
    it=obj.get('d1_iterations',[])
    out[f'P_{solver}']={'status':obj.get('status'),'seconds_integrated':obj.get('seconds_integrated'),'trace_count':len(tr),'trace_first_last':(tr[0],tr[-1]) if tr else None,'iter_count':len(it),'iter_mean':statistics.mean(it) if it else None,'max_peak_story_drift':obj.get('max_peak_story_drift'),'plastic_component_count':obj.get('plastic_component_count'),'plastic_metrics_caveat':obj.get('plastic_metrics_caveat'),'keys':list(obj.keys())}
    log=(R/f'p_{solver}.log').read_text()
    wall=re.search(r'D1_DYNAMIC_WALL_S ([\d.]+)',log)
    out[f'P_{solver}']['wall_s']=float(wall.group(1)) if wall else None
if out['P_umf']['trace_count']==out['P_sparse']['trace_count'] and out['P_umf']['trace_count']:
    ua=json.loads((R/'pout_umf/E_16s_v3.json').read_text())['d1_trace']
    ub=json.loads((R/'pout_sparse/E_16s_v3.json').read_text())['d1_trace']
    out['P_comparison']={'displacement':comparison([v[0] for v in ua],[v[0] for v in ub]),'base_reaction':comparison([v[1] for v in ua],[v[1] for v in ub])}
for solver in ('umf','sparse'):
    D=R/f'Model1_{solver}'
    x,xinfo=trace(D/'storyx.txt',20)
    y,yinfo=trace(D/'base_shear.txt',20)
    log=(R/f'coarse_{solver}.log').read_text()
    steps=[(int(i),int(n),float(u)) for i,n,u in re.findall(r'D1_STEP_ITER index=(\d+) count=(\d+) u=\s*([-+.\deE]+)',log)]
    wall=float(re.findall(r'D0_DYNAMIC_WALL_S ([\d.]+)',log)[-1])
    solve=re.search(r'D0_DYNAMIC_SOLVE_SECONDS ([\d.]+)',log)
    out[f'coarse_{solver}']={'story':xinfo,'shear':yinfo,'steps':len(steps),'iter_mean':statistics.mean(v[1] for v in steps),'wall_s':wall,'wall_per_step_s':wall/len(steps),'solve_s':float(solve.group(1)) if solve else None,'f':float(solve.group(1))/wall if solve else None, 'all_rc_zero':len(re.findall(r'D0_STEP index=\d+ rc=0 ',log))==20,'finite':all(math.isfinite(v) for row in x+y for v in row)}
X=[trace(R/f'Model1_{s}/storyx.txt',20)[0] for s in ('umf','sparse')]
Y=[trace(R/f'Model1_{s}/base_shear.txt',20)[0] for s in ('umf','sparse')]
out['coarse_comparison']={'time_match':all(abs(a[0]-b[0])<1e-9 for a,b in zip(X[0],X[1])) and all(abs(a[0]-b[0])<1e-9 for a,b in zip(Y[0],Y[1])),'displacement_roof_node_17367':comparison([r[-1] for r in X[0]],[r[-1] for r in X[1]]),'total_base_x':comparison([sum(r[1:]) for r in Y[0]],[sum(r[1:]) for r in Y[1]])}
print(json.dumps(out,ensure_ascii=False,indent=2))
