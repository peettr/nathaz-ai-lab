import csv, json, math, re, statistics
from pathlib import Path
root=Path(__file__).parent/'D1_stageA_evidence_20261128'
rows=[]
for model in ('p','coarse'):
    for i in range(1,6):
        text=(root/f'{model}_{i}.log').read_text()
        if model=='p':
            before=float(re.search(r'D1_DYNAMIC_TIMER_BEFORE solve_calls=\d+\nsolve_seconds=([\d.eE+-]+)',text).group(1))
            after=float(re.search(r'D1_DYNAMIC_TIMER_AFTER solve_calls=\d+\nsolve_seconds=([\d.eE+-]+)',text).group(1))
            calls_before=int(re.search(r'D1_DYNAMIC_TIMER_BEFORE solve_calls=(\d+)',text).group(1))
            calls_after=int(re.search(r'D1_DYNAMIC_TIMER_AFTER solve_calls=(\d+)',text).group(1))
            wall=float(re.search(r'D1_DYNAMIC_WALL_S ([\d.eE+-]+)',text).group(1))
            steps=200
            ok='DONE E completed' in text and 'FORCE (32768, 62) (201, 62)' in text
            iterations=(calls_after-calls_before)/steps
            solve=after-before
        else:
            before=float(re.search(r'D0_DYNAMIC_SOLVE_BEFORE ([\d.eE+-]+)',text).group(1))
            solve=float(re.search(r'D0_DYNAMIC_SOLVE_SECONDS ([\d.eE+-]+)',text).group(1))
            wall=float(re.search(r'D0_DYNAMIC_WALL_S ([\d.eE+-]+)',text).group(1))
            step_rows=re.findall(r'D0_STEP index=(\d+) rc=([-\d]+) wall_s=([\d.eE+-]+)',text)
            iter_rows=re.findall(r'D1_STEP_ITER index=(\d+) count=(\d+) u=\s*([^\s]+)',text)
            steps=len(step_rows)
            ok=steps==50 and all(int(x[1])==0 for x in step_rows) and len(iter_rows)==50 and all(math.isfinite(float(x[2])) for x in iter_rows) and 'D1_FIFTY_STEPS_OK rc=0' in text
            iterations=sum(int(x[1]) for x in iter_rows)/steps
        rows.append(dict(model=model,repeat=i,steps=steps,ok=ok,wall_s=wall,solve_s=solve,f=solve/wall,step_wall_s=wall/steps,mean_newton_iterations=iterations,solve_calls_delta=(calls_after-calls_before if model=='p' else '')))
out=Path(__file__).parent/'D1_stageA_repeats_20261128.csv'
with out.open('x',newline='') as f:
    writer=csv.DictWriter(f,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
for model in ('p','coarse'):
    subset=[r for r in rows if r['model']==model]
    print(model, 'all_pass',all(r['ok'] for r in subset),'f_median',statistics.median(r['f'] for r in subset),'f_min',min(r['f'] for r in subset),'f_max',max(r['f'] for r in subset),'step_median',statistics.median(r['step_wall_s'] for r in subset),'step_max',max(r['step_wall_s'] for r in subset),'iter_median',statistics.median(r['mean_newton_iterations'] for r in subset),'iter_max',max(r['mean_newton_iterations'] for r in subset))
    export=json.loads((root/f'{"p" if model=="p" else "coarse"}_export_result.json').read_text())
    dynamic=[x for x in export if x['step']>0]
    print('exports',len(dynamic),'steps',[x['step'] for x in dynamic],'dof',set(x['dof'] for x in dynamic),'nnz',set(x['nnz'] for x in dynamic),'max_scipy_delta',max(x['scipy_relative_solution_difference'] for x in dynamic))
print('csv',out)
