from pathlib import Path as P
import hashlib,json,datetime,difflib,re,subprocess as sp,csv
p=next(P().glob('prod*/tol*/batch*/approved5*'));d=p/'eq03_c44519f3';o=P('eqfix_9c090377');o.mkdir()
sha=lambda x:hashlib.sha256(x.read_bytes()).hexdigest()
a=list(map(json.loads,(p/'audit_partial34.jsonl').read_text().splitlines()));ref={u['started']['case']:(u['gates'][u['started']['case']]['factor'],u['started']['index'],u['started']['sha256']) for u in a};keys={'F042':{'WIND':(),'EQ':(7,8,9)},'F056':{'WIND':(),'EQ':(8,9)}}
assert sum([u['missing'] for u in a],[])==[[c,'EQ',i] for c in keys for i in keys[c]['EQ']]
for line in (d/'inputs_v5.sha256').read_text().splitlines():
 h,n=line.split();f=d/n
 if n in ['EXPERIMENT_CARD.md','offline.txt'] or n.endswith('.diff'):continue
 assert sha(f)==h,n
 if n not in ['submit_wave.sh','write_gate.py','production_wave.py','mirror.py','preflight_46aa038f.py']:(o/n).write_bytes(f.read_bytes());continue
 s=f.read_text();t=s
 if n=='submit_wave.sh':t=s.replace(d.name,o.name).replace('L33eq03','L33eqfix').replace('01:00:00','02:00:00').replace('timeout 3300','timeout 6900').replace('72000000','24000000')
 if n=='write_gate.py':t=s.replace('72000000','24000000').replace('70000000','22000000')
 if n=='preflight_46aa038f.py':t=re.sub(r">=\{.*",">={'F042','F056'}",s)
 if n=='production_wave.py':t=re.sub('(?m)^KEYS = .*','KEYS = '+repr(keys),s).replace('attempted!=60 or written!=60','attempted!=5 or written!=5')
 if n=='mirror.py':t='import json\nref='+repr(ref)+'\nseen=set()\n'+s.replace('        if \'"stage": "written"\'', '''        if s.startswith('{'):
            r=json.loads(s)
            if r.get('stage') in ('calibrated','load'):
                c=r['case']; f,i,h=ref[c]
                if r['stage']=='calibrated':
                    assert c not in seen and abs(r['factor']-f)<=1e-6*f,(c,r['factor'],f)
                    seen.add(c)
                else:
                    assert c in seen and r['kind']=='EQ' and (r['index']!=i or r['sha256']==h),r
        if '"stage": "written"' ''')
 assert t!=s,n
 (o/n).write_text(t);(o/(n+'.diff')).write_text(''.join(difflib.unified_diff(s.splitlines(True),t.splitlines(True),str(f),str(o/n))))
for f in o.glob('*.py'):compile(f.read_text(),str(f),'exec')
sp.run(['bash','-n',o/'submit_wave.sh'],check=True)
ns={};exec((o/'write_gate.py').read_text(),ns);lim=ns['limits'];lim(24000000-4107,251,455000004107,11)
for args in [(24000000-4106,251,500000000000,11),(0,252,500000000000,11),(0,0,455000004106,11)]:
 try:lim(*args)
 except ns['WriteStop'] as ex:print(ex)
 else:raise AssertionError
(o/'plan.csv').write_text('root,cap_B,output_B,items,keys\neqfix_9c090377,24000000,22000000,252,5\n')
(o/'EXPERIMENT_CARD.md').write_text(f'''#9c090377 L26.33-批-20261213-15 CO-6833c8c3 #8973d917
① 旧根超时五键能按原判据补齐。② 生产驱动相对eq03只改KEYS、末计数；包级帽24MB、单核2h，镜像只读断言旧校准和两条摘要。{keys}
③ {o.resolve()}/production_wave.py {sha(o/'production_wave.py')} submit_wave.sh {sha(o/'submit_wave.sh')} 原日志见approved5f62800f/audit_partial34.jsonl {ref}
④ 作业见同级reg9c.txt /groups/kareem/[用户]/L26_33_20261208/{o}/run.stdout
⑤ {datetime.datetime.now().astimezone()} 退出0且5条唯一，双模态、谱、延性[2,4]、峰值与转存规则照旧，校准相对差≤1e-6，重叠荷载摘要相同，否则停。
''')
(o/'inputs_v5.sha256').write_text(''.join(sha(f)+'  '+f.name+'\n' for f in sorted(o.iterdir())))
print(o.resolve(),sha(o/'inputs_v5.sha256'),sum(x.stat().st_size for x in o.iterdir()),len(list(o.iterdir())))
