from pathlib import Path
import json,re,shutil,subprocess,sys
p=Path(__file__).resolve().parent
out=p/'short_h003'; out.mkdir()
case=out/'case'
subprocess.run([sys.executable,str(p.parent/'ogrid_wake_20261201/make_ogrid_wake.py'),str(case),'2.0','0.003','40','0.02','4.5','120'],check=True)
assert json.loads((case/'ogrid_design.json').read_text())['cells']==4418560
s=(p.parent/'ogrid_wake_20261201/case_W1_dicts/system/controlDict').read_text()
def entry(key,val):
 global s
 s,n=re.subn(r'(?m)^'+key+r'\s+[^;]+;', f'{key} {val};',s); assert n==1,key
for k,v in dict(startFrom='startTime',endTime='2.05',writeInterval='2.05',purgeWrite='2',runTimeModifiable='false',timePrecision='12').items(): entry(k,v)
# Reference St=0.132, T/200=0.0378788; executes shear stress only at the matching probe cadence.
s,n=re.subn(r'writeControl timeStep; writeInterval 80;', 'writeControl runTime; writeInterval 0.037878788;',s); assert n==5,n
s=s.replace('executeControl timeStep; executeInterval 80;', 'executeControl runTime; executeInterval 0.037878788;')
s=s.replace('type yPlus; libs (fieldFunctionObjects); writeControl writeTime;', 'type yPlus; libs (fieldFunctionObjects); executeControl writeTime; writeControl writeTime; writeFields true; useNamePrefix false;')
(case/'system/controlDict').write_text(s)
base=(case/'constant/turbulenceProperties').read_text()
assert 'IDDESDelta' in base and 'SpalartAllmarasIDDES' in base
paper='''simulationType LES;
LES
{
    LESModel SpalartAllmarasIDDESPaper;
    turbulence on;
    printCoeffs on;
    delta IDDESDeltaPaper;
    IDDESDeltaPaperCoeffs
    {
        Cw 0.15;
        fdLimit 0.01;
        Clim 0.15;
        maxDeltaxyzCoeffs { deltaCoeff 2; }
        hmaxOuter DeltaLiutexTilde;
        DeltaLiutexTildeCoeffs { deltaCoeff 1.035; }
    }
}
'''
(out/'turbulenceProperties.dR').write_text(base.split('simulationType')[0]+paper)
entry('startFrom','latestTime'); entry('stopAt','nextWrite'); entry('endTime','10'); entry('writeControl','timeStep'); entry('writeInterval','RESTART_INDEX_PLUS_300')
s=s.replace('functions\n{','libs ("libDEScoverPaper_f17f4d1.so");\nfunctions\n{\n    deltaOut { type writeObjects; libs (utilityFunctionObjects); writeControl writeTime; writeOption anyWrite; objects (delta "IDDESDeltaPaper.fd"); }',1)
(out/'controlDict.dR').write_text(s)
for f in ('job.sh','audit.C','reduce_short.py','measure.py'):
 shutil.copy2(p/f,out/f)
