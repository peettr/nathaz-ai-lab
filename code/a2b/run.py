from pathlib import Path as P
import os,json,shlex,subprocess,time,datetime,hashlib,sys
os.chdir(P(__file__).parent)
v=P('descriptions_V.jsonl');t=P('../a2/text_queries.json')
assert hashlib.sha256(v.read_bytes()).hexdigest()=='00e2328679751eb3f6b342b13b7473ce04cbbdf9166c0939c7d660a09d6037d9'
assert hashlib.sha256(t.read_bytes()).hexdigest()=='f62692c433dc8297ee4931c9d81ee38b8599e76991121aa64014f729aef82a49'
ctx=os.environ['RC_DELEGATE_CTX']
def call(label,args):
 with open(label+'.json','x') as f:
  stamp=datetime.datetime.now().astimezone().isoformat(); start=time.monotonic()
  p=subprocess.run(['rc-kb','--ctx',ctx,'figs',*args],stdin=subprocess.DEVNULL,capture_output=True,text=True)
  d=dict(time=stamp,seconds=round(time.monotonic()-start,3),args=args,code=p.returncode,out=p.stdout.replace(ctx,'[redacted]'),err=p.stderr.replace(ctx,'[redacted]'))
  json.dump(d,f,ensure_ascii=False)
 with open('RUN.md','a') as f:
  print(f'\n{label} {stamp} {d["seconds"]} s exit={p.returncode}\n\n    rc-kb --ctx "$RC_DELEGATE_CTX" figs '+shlex.join(args)+'\n\nstderr: '+(d['err'] or '无'),file=f)
 print(label,p.returncode,d['seconds'],len(d['out']),flush=True)
 if p.returncode: print(d['err'][:180]);sys.exit(1)
 return d['out']
if __name__=='__main__':
 queries=[('V_'+r['id'],[r['zh'],'--en',r['en'],'-n','5']) for r in map(json.loads,v.read_text().splitlines())]+[('T_'+k,[s,'-n','5']) for k,s in sorted(json.loads(t.read_text()).items())]
 for label,args in queries[slice(*map(int,sys.argv[1:]))]:call(label,args)
