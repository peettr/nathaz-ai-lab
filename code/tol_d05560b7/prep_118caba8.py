from pathlib import Path as P
import hashlib,ast,difflib,csv,subprocess
p=P(__file__).resolve().parent
src=(p/'build_v5_16d815b7.py').read_text().split('for r in v[:4]:')[0]
exec(src)
out=p/'draft_118caba8';out.mkdir()
seen.update((r['case'],t,j) for r in v[:4] for t in ('WIND','EQ') for j in range(10))
assert len(seen)==900
for i in [4,6,8,10,11,12,13,14,15]:
 rr=v[i:i+2] if i<10 else [v[i]];ks=[r['case'] for r in rr];k='_'.join(ks);d=out/('v5_'+k+'_118caba8');root='/groups/kareem/[用户]/L26_33_20261208/'+d.name
 for r in rr:
  f=r['case'];assert g[f]['floor_count']==r['floors'] and g[f]['split']==r['split']=='validation'
  assert {int(x['wind_index']) for x in rows(s/'wind_seeds.csv') if x['geometry_id']==f}==set(range(1,10))
 a=orig.decode().splitlines(True);z=a.copy();z[182]='KEYS = '+repr({f:{t:tuple(range(10)) for t in ('WIND','EQ')} for f in ks})+'\n';n=20*len(ks);z[369]=a[369].replace('!=40','!='+str(n));assert z[369].count('!='+str(n))==2
 assert [j+1 for j,(x,y) in enumerate(zip(a,z)) if x!=y]==([183] if n==40 else [183,370])
 keys={(f,t,j) for f,u in ast.literal_eval(z[182].split(' = ')[1]).items() for t,ii in u.items() for j in ii};assert len(keys)==n and seen.isdisjoint(keys);seen.update(keys)
 b=files.copy();b['production_wave.py']=''.join(z).encode();diff=''.join(difflib.unified_diff(a,z,'ac7e9a58',k));z[182]=a[182];z[369]=a[369];assert ''.join(z).encode()==orig
 sec=sum(int(r['app_timeout_s']) for r in rr);mins=int(sum(float(r['wall_h']) for r in rr)*60);wall=f'{mins//60:02}:{mins%60:02}:00';assert sec<mins*60<=43200
 b['submit_wave.sh']=b['submit_wave.sh'].decode().replace('L2633B13DDuctility','L2633'+k).replace('07:30:00',wall).replace('25200 bash',str(sec)+' bash').replace('244000000','250000000').replace('/groups/kareem/[用户]/L26_33_20261208/b13d_ductility_c253f848',root).replace('inputs_c253f848','inputs_v5').encode()
 for name in ['write_gate.py','preflight_46aa038f.py']:
  b[name]=b[name].decode().replace('244000000','250000000').replace('225,','251,').replace('226','252').replace("{'F050', 'F051'}",'{'+', '.join(map(repr,ks))+'}').replace('450_000_000_000','455_000_000_000').replace('below 450','below 455').encode()
 for name,x in b.items():
  if name.endswith('.py'):compile(x,name,'exec')
 subprocess.run(['bash','-n'],input=b['submit_wave.sh'],check=True);d.mkdir();(out/(k+'.diff')).write_text(diff)
 for name,x in b.items():(d/name).open('xb').write(x)
 print(k,sec,wall,sum(map(len,b.values())),sha(b['production_wave.py'])[:12])
assert len(seen)==1140
