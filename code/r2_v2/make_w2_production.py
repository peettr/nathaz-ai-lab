#!/usr/bin/env python3
"""R50.1 v1.4 dictionary generator; no network, no scheduler."""
import argparse, csv, hashlib, json, math, re, shutil
from pathlib import Path

HERE=Path(__file__).resolve().parent
MATRIX={'A0':('W2-40',False,3),'B0':('W2-40',True,3),'A1':('W2-20',False,2),'A2':('W2-20',True,2),'A3':('W2-10',False,2),'A4':('W2-10',True,2),'C1':('W2c',False,2),'C2':('W2c',True,2)}
CELLS={'W2-40':4418560,'W2-20':2209280,'W2-10':1104640,'W2c':840200}
SECS={'W2-40':1.5824,'W2-20':.7912,'W2-10':.3956,'W2c':.301}
DT=.0005542691

def foamdict(start,end,stats,dr,ascii=False):
    s=(HERE/'templates/control.W1').read_text()
    s=re.sub(r'(?m)^    (yPlus1|courant) \{.*\}\n','',s)
    s=re.sub(r'(?m)^    wss1 \{.*\}', '    wss1 { type wallShearStress; libs (fieldFunctionObjects); patches (cylinder); executeControl timeStep; executeInterval 1; writeControl none; }',s)
    s=s.replace('writeControl timeStep; writeInterval 80;', 'writeControl runTime; writeInterval 0.04;')
    pts=[(x,sgn*(.52+.04*i),z) for x in (0,.5) for sgn in (1,-1) for z in (1,3) for i in range(25)]
    out='    shearU\n    {\n        type probes; libs (sampling); fields (U); interpolationScheme cellPoint;\n        writeControl runTime; writeInterval 0.04;\n        probeLocations\n        (\n'+''.join(f'            ({x:g} {y:.2f} {z:g})\n' for x,y,z in pts)+'        );\n    }\n'
    if stats is not None:
        out+=f'''    averages
    {{
        type fieldAverage; libs (fieldFunctionObjects);
        timeStart {stats:.12g}; restartOnRestart false; restartOnOutput false;
        executeControl timeStep; executeInterval 1;
        writeControl writeTime;
        fields (U {{ mean yes; prime2Mean yes; base time; }} p {{ mean yes; prime2Mean yes; base time; }});
    }}
'''
    if dr:
        out+='    deltaOut { type writeObjects; libs (utilityFunctionObjects); writeControl writeTime; writeOption anyWrite; objects (delta "IDDESDeltaPaper.fd"); }\n'
    header='''FoamFile { version 2.0; format ascii; class dictionary; object controlDict; }
application pimpleFoam;
startFrom latestTime;
stopAt endTime;
deltaT 0.0002;
adjustTimeStep yes;
maxCo 0.9;
maxDeltaT 0.002;
writeControl adjustableRunTime;
purgeWrite 0;
writePrecision 12;
writeCompression off;
timeFormat general;
timePrecision 12;
runTimeModifiable false;
'''+f'endTime {end:.12g};\nwriteInterval {end-start:.12g};\nwriteFormat {"ascii" if ascii else "binary"};\n'
    if dr: header+='libs ("libDEScoverPaper_f17f4d1.so");\n'
    return header+'functions'+s.split('\nfunctions',1)[1].rsplit('}',1)[0]+out+'}\n'

def hashnum(s):
    return int.from_bytes(hashlib.sha256(s.encode('ascii')).digest()[:4],'big')

def seedof(arm,r): return 1000*hashnum(arm)+r

def csvout(path,rows):
    with path.open('x',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)

def generate(out, freq, starts, reference):
    out.mkdir(parents=True,exist_ok=False)
    estimates=[]; seeds=[]
    for arm,(grid,dr,nrep) in MATRIX.items():
        st=freq[grid]; arm_end=80+20/st; duration=1/st
        root=out/arm; shutil.copytree(HERE/'templates'/grid,root/'case')
        for name in (root/'case/system/controlDict',): name.unlink() # generated copy, not source
        if dr: shutil.copyfile(HERE/'templates/turbulenceProperties.dR',root/'case/constant/turbulenceProperties')
        def phase(run, label, start, end, avg, source):
            step_h=SECS[grid]/DT/3600
            total=math.ceil((end-start)*step_h/130)
            for i in range(total):
                a=start+(end-start)*i/total; b=start+(end-start)*(i+1)/total
                seg=f'{label}_{i+1:02d}'; p=out/run/seg; (p/'system').mkdir(parents=True)
                (p/'system/controlDict').write_text(foamdict(a,b,avg,dr))
                cells=CELLS[grid]; n_steps=math.ceil((b-a)/DT); samples=math.ceil((b-a)/.04)+1
                # Binary FP64: U,p,nuTilda,nut,phi (~3 scalar faces per cell). Allow patch/metadata and extra registered fields.
                checkpoint=104*cells+4_000_000+(16*cells if dr else 0)
                average=(88*cells+4_000_000) if avg is not None and b>avg else 0
                probes=samples*35_000; forces=220*n_steps
                estimate=math.ceil(1.25*(checkpoint+average+probes+forces)+2_000_000)
                (p/'segment.json').write_text(json.dumps(dict(arm=arm,run=run,segment=seg,phase=label,grid=grid,dr=dr,start=a,end=b,stats_start=avg,checkpoint_source=source,perturb=(label=='discard5' and i==0),estimate_bytes=estimate,wall_limit_h=160,reference_only=reference),indent=2)+'\n')
                estimates.append(dict(arm=arm,run=run,segment=seg,phase=label,grid=grid,start=f'{a:.12g}',end=f'{b:.12g}',planned_solver_h=round((b-a)*step_h,2),wall_limit_h=160,checkpoint_bytes=checkpoint,fieldAverage_bytes=average,probe_bytes=probes,force_bytes=forces,estimated_bytes=estimate,reference_only=reference))
                source=f'{run}/{seg}';
            return source
        parent=phase(arm,'discard20',80,arm_end,None,f'precursor:{grid}:80')
        for r in range(1,nrep+1):
            run=f'{arm}_r{r}'; (out/run).mkdir(); seed=seedof(arm,r)
            stats=starts.get(run,arm_end+5*duration)
            if stats<=arm_end or not math.isclose((stats-arm_end)*st,5,rel_tol=1e-8): raise ValueError(f'{run}: statistics start violates 5-period discard')
            seeds.append(dict(arm=arm,run=run,r=r,number_hash=hashnum(arm),seed=seed))
            base=phase(run,'discard5',arm_end,stats,stats,parent)
            n1,n2=(20,50) if nrep==3 else (30,75)
            first=phase(run,'read1',stats,stats+n1*duration,stats,base)
            phase(run,'read2_conditional',stats+n1*duration,stats+n2*duration,stats,first)
    csvout(out/'seed_table.csv',seeds); csvout(out/'writeback_estimates.csv',estimates)
    (out/'plan.json').write_text(json.dumps(dict(St_ref=freq,stats_start_overrides=starts,reference_only=reference),indent=2)+'\n')
    for name in ('make_w2_production.py','perturb.py','run_segment.py'):
        shutil.copyfile(HERE/name,out/name)
    shutil.copytree(HERE/'templates',out/'templates')
    index=sorted(p for p in out.rglob('*') if p.is_file());
    (out/'SHA256SUMS').write_text(''.join(f'{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.relative_to(out)}\n' for p in index))

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('--out',type=Path,required=True)
    mode=p.add_mutually_exclusive_group(required=True); mode.add_argument('--st-ref-json',type=Path); mode.add_argument('--reference-estimate',action='store_true')
    p.add_argument('--stats-start-json',type=Path)
    a=p.parse_args(); freq={g:.132 for g in CELLS} if a.reference_estimate else json.loads(a.st_ref_json.read_text()); starts=json.loads(a.stats_start_json.read_text()) if a.stats_start_json else {}
    if set(freq)!=set(CELLS) or any(not math.isfinite(s) or not 0<s<1 for s in freq.values()): p.error('St_ref must be four finite frequencies in (0,1)')
    if not set(starts)<=set(f'{arm}_r{r}' for arm,(_,_,n) in MATRIX.items() for r in range(1,n+1)): p.error('unknown replica key in stats start')
    generate(a.out,freq,starts,a.reference_estimate)
