import csv, math, re
from pathlib import Path

p=Path(__file__).resolve().parent
w=p/'wave1_package_0ee2d48a'
report=p.parent/'第一波终态小结_0ee2d48a_20261209.md'
assert report.is_file()
def read(name):
    with (p/name).open() as f: return list(csv.DictReader(f))
def write(name,rows):
    with (p/name).open('x',newline='') as f:
        out=csv.DictWriter(f,fieldnames=list(rows[0]));out.writeheader();out.writerows(rows)
frames={x['case']:x for x in read('replan_frames_v2_0ee2d48a.csv')}
v2=read('replan_batches_v2_0ee2d48a.csv')
old=[b for b in v2 if int(b['wave'])>1]
regular=[c for b in old for c in b['cases'].split()]
assert len(regular)==len(set(regular)) and not {'F240','F214','F234','F200'}&set(regular)

def piece(case,wind=None,eq=None):
    r=frames[case]; floors=int(r['floors']); margin=1.50 if floors>=20 else 1.15
    n=int(r['wind']) if wind is None else wind; m=int(r['eq']) if eq is None else eq
    assert 0<=n<=10 and 0<=m<=10 and n+m
    ws,es,oh=map(float,(r['wind_s'],r['eq_s'],r['overhead_s']))
    if floors>=20:
        # F240 first-wave completed winds averaged ~2193 s; first-wave timings do not prove all models this slow.
        # Use the observed high-floor cost as a planning floor, not as an upper bound.
        ws=max(ws,2193); es=max(es,135.78); oh=max(oh,598.0659)
    raw=(n*ws+m*es+oh)/3600
    if n==int(r['wind']) and m==int(r['eq']):
        b=int(r['estimated_write_bytes']); upper=int(r['all500_allfallback_upper_bytes'])
    else:
        cols=2*floors+1
        b=n*(128+60001*4*cols)+m*(128+4001*4*cols+math.ceil(.55*640320))
        upper=n*(128+300001*4*cols+4800320)+m*(128+20001*4*cols+640320)
    return dict(case=case,floors=floors,tier=r['tier'],wind=n,eq=m,wind_s=ws,eq_s=es,overhead_s=oh,multiplier=margin,raw=raw,guarded=raw*margin,b=b,upper=upper)

repairs=[('b05r240',[piece('F240',1,10)]),('b05r214',[piece('F214')]),('b05r234',[piece('F234')])]
assert sum(i['wind']+i['eq'] for _,xs in repairs for i in xs)==41
plan=repairs.copy(); allpieces=[]
for b in old:
    units=[piece(c) for c in b['cases'].split()]; groups=[]; current=[]
    for a in units:
        assert a['guarded']<=11.5, a
        if current and sum(x['guarded'] for x in current)+a['guarded']>11.5:
            groups.append(current);current=[]
        current.append(a)
    groups.append(current)
    for i,items in enumerate(groups):
        plan.append((b['batch']+(chr(97+i) if len(groups)>1 else ''),items))
assert [x['case'] for _,xs in plan[3:] for x in xs]==regular
rows=[]; committed=float(v2[3]['cumulative_reserved_core_h']); assert committed==342.75
for i,(name,items) in enumerate(plan):
    wave=2+i//4; app=max(1800,math.ceil(sum(x['guarded'] for x in items)*2)*1800); wall=app/3600+.5
    assert app<=41400 and wall<=12
    committed+=wall
    n=sum(x['wind'] for x in items); m=sum(x['eq'] for x in items)
    estimate=sum(x['b'] for x in items)+2_000_000
    cap=math.ceil(1.4*estimate/1e6)*1_000_000
    item_cap=26+5*(n+m)
    assert cap<=3_200_000_000
    rows.append(dict(batch=name,wave=wave,tier=items[0]['tier'],cases=' '.join(x['case'] for x in items),floors=' '.join(str(x['floors']) for x in items),wind=n,eq=m,estimated_core_h=round(sum(x['raw'] for x in items),4),margin_core_h=round(sum(x['guarded'] for x in items),4),app_timeout_s=app,wall_h=wall,estimated_write_bytes=estimate,proposed_hard_cap_bytes=cap,proposed_item_cap=item_cap,all500_allfallback_upper_bytes=sum(x['upper'] for x in items)+2_000_000,root=f'/groups/kareem/[用户]/L26_33_20261208/{name}_8ad16e41',launch_status='pending_dual_receipts_and_live_gates',cumulative_reserved_core_h=committed,reserve_screen='within_650' if committed<=650 else 'hold_above_650'))
    allpieces.extend(dict(batch=name,wave=wave,**x) for x in items)
assert (sum(x['wind'] for x in rows),sum(x['eq'] for x in rows))==(2251,2270)

notes={
'b03':'1906144，12-09 20:56:03 美东，退出 0；60/60 通过，求解失败 0。100 Hz 最大误差 0.280061%，500 Hz 转存 0；6 条回退、39 步、最深第 2 级。整根 314,457,705 B、109 个普通文件。框架阶段单槽 10.493 h，非调度记账。',
'b04':'1906145，12-09 21:50:14 美东，退出 0；60/60 通过，求解失败 0。100 Hz 最大误差 0.324400%，500 Hz 转存 0；6 条回退、62 步、最深第 2 级。整根 334,938,673 B、109 个普通文件。框架阶段单槽 11.387 h，非调度记账。',
'b05':'1906146，12-09 21:56:58 美东，退出 124：高层风载耗时低估，触及 11.5 h 应用限时，停在 F240 WIND_09，未见终止性求解失败或阶梯耗尽记录。29/70 已验（F200 全 20 条、F240 WIND_00–08），保留不重算。缺 41 键：F240 WIND_09 与 EQ_00–09；F214 WIND_00–09 与 EQ_00–09；F234 生产 EQ_00–09（非 PILOT）。已交项 100 Hz 最大误差 0.235730%，500 Hz 转存 0；6 条回退、260 步、最深第 3 级。整根 200,913,001 B、77 个普通文件。',
'b06':'1906147，12-09 18:47:53 美东，退出 0；60/60 通过，求解失败 0。100 Hz 最大误差 0.414759%，500 Hz 转存 0；11 条回退、292 步、最深第 3 级。整根 292,385,348 B、114 个普通文件。框架阶段单槽 8.340 h，非调度记账。',
}
for tag,note in notes.items():
    card=w/tag/'EXPERIMENT_CARD.md'; source=card.read_text()
    assert source.count('\n⑤ ')==1 and '已提取：' not in source and all(s in report.read_text() for s in re.findall(r'190614[4-7]',note))
    card.write_text(source.rstrip()+f'\n\n终态回填（#8ad16e41）：{note} qacct 缺记账文件。\n\n已提取：{report}\n')
write('replan_batches_v3_8ad16e41.csv',rows)
write('replan_frames_v3_8ad16e41.csv',allpieces)
for r in rows[:4]: print(r)
print('jobs',len(rows),'frames',len(allpieces),'reserve',committed,'estimated bytes',sum(r['estimated_write_bytes'] for r in rows))
