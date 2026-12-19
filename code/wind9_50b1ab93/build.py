from pathlib import Path as P
import hashlib,difflib,json,ast,math
src=P('../../b13d_ductility_c253f848/production_wave.py').read_text()
assert hashlib.sha256(src.encode()).hexdigest()=='ac7e9a58714c7c63c0061c289d37fd5eedc0a3cade5e4d7bdb875640e35ba2ab'
def save(name,s):
 if name.endswith('.py'):ast.parse(s)
 with open(name,'x') as f:f.write(s)
 print(name,hashlib.sha256(s.encode()).hexdigest())
a=src.replace("ops.test('NormDispIncr',1e-7,30)","ops.test('NormDispIncr',1e-9 if kind=='WIND' else 1e-7,30)")
b=a.replace('if trace_path else None',"if trace_path and kind!='WIND' else None").replace('        rhs=np.asarray',"        if kind=='WIND': return\n        rhs=np.asarray").replace('        validate_summary(summary)',"        if kind!='WIND': validate_summary(summary)").replace("keep_trace=bool(info['fallback_steps'])","keep_trace=kind!='WIND' and bool(info['fallback_steps'])").replace('                local_trace.unlink()',"                if kind!='WIND': local_trace.unlink()")
for name,s in [('on',a),('off',b)]:
 save(name+'.py',s);save(name+'.diff',''.join(difflib.unified_diff(src.splitlines(True),s.splitlines(True),'production_wave.py',name+'.py')))
rows=[(l.split('/')[0],json.loads(l.split(':',1)[1])) for l in open('records.txt')]
plan={};sec=0
for c in 'F178 F008 F051 F057 F082 F074 F099 F098 F200 F111 F114 F214 F240'.split():
 v=[(r['max_relative_drift_peak_error'],-r['index'],folder,r) for folder,r in rows if r['case']==c and r['kind']=='WIND' and r['stage']=='checks'];assert len(v)==10 and {-x[1] for x in v}==set(range(10)) and all(math.isfinite(x[0]) and max(x[3]['by_floor'])==x[0] for x in v)
 e,i,d,r=next(x for x in v if x[1]==-6) if c=='F178' else max(v);plan[c]=[d,-i,len(r['by_floor']),e];sec+=r['seconds']*({'F178':4,'F008':3}.get(c,1));print(c,plan[c])
print('wind hours projected +17%',sec*1.17/3600);save('plan.json',json.dumps(plan,indent=2))
s=P('../tol_9266c1ad_r2/submit.sh').read_text().replace('L2633Tol9266','L2633Wind9').replace('02:00:00','06:00:00').replace('tol_9266c1ad_r2','wind9_50b1ab93').replace('6600 python3','21100 python3').replace('test -w "$scratch"','test -w "$scratch"\ntest "$(df -B1 --output=avail "$scratch" | tail -1)" -gt 2000000000').replace('exec >run.stdout 2>run.stderr','exec >run.stdout 2>run.stderr\nulimit -f 32768')
save('submit.sh',s)
