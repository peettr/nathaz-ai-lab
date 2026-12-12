import ast,csv,hashlib,json,shutil,subprocess
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

P=Path(__file__).resolve().parent
SRC=P/'wave1_package_0ee2d48a/b05'
DEST=P/'rolling_package_46aa038f'

def digest(path): return hashlib.sha256(path.read_bytes()).hexdigest()
def replace(text, changes):
    for a,b in changes:
        assert text.count(a)==1,a
        text=text.replace(a,b,1)
    return text

man={name:h for h,name in (x.split() for x in (SRC/'inputs.sha256').read_text().splitlines())}
for name,h in man.items():
    if name!='EXPERIMENT_CARD.md': assert digest(SRC/name)==h,name
with (P/'replan_batches_v3_8ad16e41.csv').open() as f:
    names=('b19c', 'b11b', 'b11c', 'b12a', 'b12b', 'b14a', 'b14b')
    specs=[r for r in csv.DictReader(f) if r['batch'] in names]
grants={'b19c': ('/groups/kareem/[用户]/L26_33_20261208/b19c_8ad16e41', 'F196', '2', '5000', '134000000', '126'), 'b11b': ('/groups/kareem/[用户]/L26_33_20261208/b11b_8ad16e41', 'F208', '10.5', '36000', '221000000', '126'), 'b11c': ('/groups/kareem/[用户]/L26_33_20261208/b11c_8ad16e41', 'F107', '4', '12600', '195000000', '126'), 'b12a': ('/groups/kareem/[用户]/L26_33_20261208/b12a_8ad16e41', 'F104 F175', '9', '30600', '369000000', '226'), 'b12b': ('/groups/kareem/[用户]/L26_33_20261208/b12b_8ad16e41', 'F205', '10.5', '36000', '221000000', '126'), 'b14a': ('/groups/kareem/[用户]/L26_33_20261208/b14a_8ad16e41', 'F088 F089', '8.5', '28800', '334000000', '226'), 'b14b': ('/groups/kareem/[用户]/L26_33_20261208/b14b_8ad16e41', 'F215', '10.5', '36000', '230000000', '126')}
assert {r['batch'] for r in specs}==set(names)
specs=sorted(specs,key=lambda r:names.index(r['batch']))
for r in specs:
    root,c,h,a,b,n=grants[r['batch']]
    assert (r['root'],r['cases'])==(root,c)
    r.update(wall_h=h,app_timeout_s=a,proposed_hard_cap_bytes=b,proposed_item_cap=n)

scopes={r['batch']:{c:{'WIND':tuple(range(10)), 'EQ':tuple(range(10))} for c in r['cases'].split()} for r in specs}
expected_old={(c,k,i) for c in ('F200','F240','F214','F234','F119','F120','F057','F235','F110','F095','F081','F082','F096','F097','F098','F238','F207','F073','F074','F008','F128','F023','F143','F050','F051') for k in ('WIND','EQ') for i in range(10)}
all_planned=[]
DEST.mkdir()
for r in specs:
    tag=r['batch']; scope=scopes[tag]; total=int(r['wind'])+int(r['eq']); root=r['root']
    assert list(scope)==r['cases'].split()
    assert [(k,sum(len(s[k]) for s in scope.values())) for k in ('WIND','EQ')]==[('WIND',int(r['wind'])),('EQ',int(r['eq']))]
    kinds={k for s in scope.values() for k,idx in s.items() if idx}
    target=DEST/tag;target.mkdir()
    app=int(r['app_timeout_s']); wall=round(float(r['wall_h'])*3600); cap=int(r['proposed_hard_cap_bytes']); items=int(r['proposed_item_cap'])
    assert app+1800<=wall<=43200 and app<=41400
    for name in man.keys()-{'EXPERIMENT_CARD.md','production_wave.py','preflight.py','write_gate.py','submit_wave.sh'}:
        shutil.copyfile(SRC/name,target/name)
    shutil.copyfile(SRC/'wind.sha256',target/'wind.sha256')
    s=replace((SRC/'production_wave.py').read_text(),[
        ('def pilot():',f'KEYS = {scope!r}\n\ndef pilot():'),
        ("plan=['F200', 'F240', 'F214', 'F234'];",'plan=list(KEYS);'),
        ("indices=(range(4,10) if continuation else range(10)) if kind=='WIND' else (range(3) if continuation else range(10))\n            if kind=='WIND' and case in ['F234']: continue","indices=KEYS[case][kind]"),
        ("written-before==(10 if case in ['F234'] else 20)","written-before==sum(map(len,KEYS[case].values()))"),
        ("attempted!=70 or written!=70 or written+failed!=attempted or loader_seen!={'WIND','EQ'}",f"attempted!={total} or written!={total} or written+failed!=attempted or loader_seen!={repr(set(sorted(kinds))) if len(kinds)==1 else repr({'WIND','EQ'})}"),
    ])
    tree=ast.parse(s)
    k=ast.literal_eval(next(n.value for n in tree.body if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='KEYS' for t in n.targets)))
    planned=[(c,kind,i) for c,a in k.items() for kind,idx in a.items() for i in idx]
    assert len(planned)==len(set(planned))==total and not expected_old&set(planned)
    all_planned.extend(planned)
    (target/'production_wave.py').write_text(s)
    s=(SRC/'write_gate.py').read_text(); s=replace(s,[('650000000',str(cap)),('>378',f'>{items}')]); (target/'write_gate.py').write_text(s)
    s=(SRC/'preflight.py').read_text().replace("{'F234', 'F240', 'F214', 'F200'}",repr(set(scope))).replace('650000000',str(cap)).replace(',377,',f',{items-1},').replace(',378,',f',{items},')
    assert s.count('500_000_000_000:')==1
    s=s.replace('500_000_000_000:', '450_000_000_000:').replace("raise WriteStop('job entry group free below 500 GB')","print('write_stop: job entry group free below 450 GB',flush=True)\n    raise SystemExit(14)")
    assert '377' not in s and '378' not in s and '650000000' not in s
    (target/'preflight.py').write_text(s)
    s=replace((SRC/'submit_wave.sh').read_text(),[
        ('L2633MaxwellB05','L2633Maxwell'+tag.upper()),
        ('h_rt=12:00:00',f'h_rt={wall//3600:02d}:{wall%3600//60:02d}:00'),
        ('/groups/kareem/[用户]/L26_33_20261208/b05_0ee2d48a',root),
        ('650000000',str(cap)),('timeout 41400',f'timeout {app}')])
    (target/'submit_wave.sh').write_text(s)
    stamp=datetime.now(ZoneInfo('America/New_York')).isoformat(timespec='seconds')
    keys=', '.join(f'{c} {kind}_{j:02d}' for c,kind,j in planned)
    card=f'''# L26.33 Maxwell 正式生产 {tag}（#46aa038f，滚动补位）

① 冻结配置下交付 {total} 个计划响应：{keys}。

② 相对第一波只变键范围和资源封装，既有产物不动；Maxwell、KrylovNewton、回退阶梯、NormDispIncr 1e-7/30、荷载种子与幅值映射及数值判据均不变。

③ production_wave.py SHA-256 {digest(target/'production_wave.py')}；submit_wave.sh SHA-256 {digest(target/'submit_wave.sh')}；实载 OpenSees SHA-256 b0985e344fb76d2f445c2b3046c37676aa02d8c632d66345a4bc927a56fee25f；其余输入见 inputs.sha256、wind.sha256。

④ {root}；run.stdout / run.exitcode；UGE long 1槽1线程、4G、0 SU；应用 {app} s，墙钟 {wall/3600:g} h；逐根双回执和作业号由提交台账另记。根拟硬帽 {cap} B / {items} 项，待写盘放行。

⑤ {stamp} 写定。全键交付、χ² 谱门、屈服校准、原步长峰值复算和实际交付响应类型读取须通过。100 Hz 任一层误差超 1% 才转 500 Hz；仅回退留全诊断。任一求解失败、阶梯耗尽、转存比例超 5%、全量外推 >750 或累计实耗 >720 核·时（总上限 800）、项目累计实写 >20 GB 或 #eb020eb0 剩余合计写盘 >15e9 B、组盘可用 <455e9 B，或本波任一作业超时，停下报告。交前组盘可用 ≥470e9 B，记录 df 原始字节；每批 ≤0.5e9 B，逐件预扣，运行中写前组盘不得小于 450e9 B，原步长完整时程仅节点 scratch；每根仅提交一次。
'''
    (target/'EXPERIMENT_CARD.md').write_text(card)
    (target/'inputs.sha256').write_text(''.join(f'{digest(target/name)}  {name}\n' for name in sorted(set(man)|{'wind.sha256'})))
    (target/'planned_keys.json').write_text(json.dumps(planned,indent=1)+'\n')
    for f in target.glob('*.py'): compile(f.read_bytes(),str(f),'exec')
    subprocess.run(['bash','-n','submit_wave.sh'],cwd=target,check=True)
    subprocess.run(['sha256sum','--quiet','-c','inputs.sha256'],cwd=target,check=True)
    ns={};exec((target/'write_gate.py').read_text(),ns); f=ns['limits']
    f(cap-4107,items-1,450000004107,11)
    for args,why in [((cap-4106,items-1,500000000000,11),'byte cap'),((0,items,500000000000,11),'item cap'),((0,0,450000004106,11),'space floor')]:
        try: f(*args)
        except ns['WriteStop'] as e: assert str(e)==why
        else: raise AssertionError(why)
    print(tag,total,'keys; manifest, shell, Python, cap fixtures OK; local only')
assert len(all_planned)==len(set(all_planned))==180
print('seven scopes, 180 unique keys; no scheduler calls')
