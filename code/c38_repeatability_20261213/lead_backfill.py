#!/usr/bin/env python3
"""Lead: verify each finished rep (CSV sha vs manifest_row, finite rows), backfill card ⑤ once, add summary row."""
import csv,hashlib,json,math,pathlib,datetime,sys
R=pathlib.Path(__file__).resolve().parent; S=R/'C38.2_重复性集合_结果汇总.md'
T=datetime.datetime.now().strftime('%m-%d %H:%M')
summ=S.read_text()
for d in sorted(p for p in R.iterdir() if p.is_dir() and (p/'verified.json').is_file() and (p/'manifest_row.csv').is_file()):
    card=d/'EXPERIMENT_CARD.md'; txt=card.read_text() if card.exists() else ''
    if 'Lead diagnosis' in txt: continue
    m=next(csv.DictReader(open(d/'manifest_row.csv'))); v=json.load(open(d/'verified.json'))
    f=R/m['file']; h=hashlib.sha256(f.read_bytes()).hexdigest()
    rows=list(csv.DictReader(open(f)))
    fin=all(math.isfinite(float(r[k])) for r in rows for k in 'uvw')
    st=v.get('status',{})
    ok = h==m['sha256'] and fin and st.get('ok') and st.get('solver_rc')==0
    print(d.name, 'OK' if ok else 'FAIL', len(rows), h[:12])
    if not ok: continue
    card.open('a').write(f"\n\n⑤ Lead diagnosis and conclusion ({T} EST): Job {m['job']} on an {m['gpu']} exited 0 with {st.get('terminal_step')} steps and {st.get('avg_samples')} averaging samples. Seed {m['seed']}. The gate and registration were verified by the bot. Lead rechecked: CSV SHA256 {h[:16]}… matches the manifest, and all {len(rows)} rows are finite. No scoring here.\n已提取：24_Urban_Wind_LBM/06_Logs/c38_repeatability_20261213/{m['file']}\n")
    line=f"| /users/[用户]/luw_c38_d846acd1/{d.name} | {m['job'].split('.')[0]} | 24_Urban_Wind_LBM/06_Logs/c38_repeatability_20261213/{m['file']} |\n"
    if d.name not in summ: summ+=line
S.write_text(summ)
