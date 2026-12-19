from pathlib import Path as P
import hashlib,json,sys,math
for role in sys.argv[1:]:
 d=P(role+'_24b12a11');num=['b0','one','four'].index(role)+1
 def write(name,s):
  with (d/name).open('x') as f:f.write(s)
 def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
 card=P(role+'.card').read_text().replace('待交',f'CO-1ab62186 #806a60fc-{num} 24G 50MB ≤64项 ID见登记回执')
 if num>1:
  x=json.loads(P('rms.json').read_text());assert x['dev']==(d/'dev.digest').read_text().strip()
  for k in ('EQ','WIND'):
   s,n,c=x['stats'][k];assert c==270 and math.sqrt(s/n)==x['physical'][k]>0
  write('constants.json',json.dumps(x)+'\n');card+='输入除数（广播前；风含均值）来自B0 input_constants：'+json.dumps(x)+'\n'
 def manifest():return ''.join(sha(p)+'  '+p.name+'\n' for p in sorted(d.iterdir()))
 write('config.sha256',manifest());write('EXPERIMENT_CARD.md',card.replace('@SHA@',sha(d/'config.sha256')));write('inputs.sha256',manifest());print(d,sha(d/'inputs.sha256'))
