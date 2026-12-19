from pathlib import Path
import shutil,hashlib,sys
from datetime import datetime
base=Path('/groups/kareem/[用户]/L22_6/L22_6_T11_private/cal_split_b999d4d5')
a=base/'smoke_20261201_02'; b=base/'smoke_20261201_03'
rows=[ln.split() for ln in (a/'SHA256SUMS').read_text().splitlines() if ln.strip()]
h=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
assert all(h(a/p)==v for v,p in rows)
fixture=sys.stdin.read(); compile(fixture,'calibration_fixture.py','exec'); assert 'def select_direct_model(' in fixture
s=(a/'run_smoke.sh').read_text().replace(str(a),str(b)).replace('L22_T11_b999d4d5_smoke','L22_T11_b999d4d5_smoke03')
s=s[:s.index('for arm in ref direct; do')]+'''case="$root/cases/direct_kw_n16"
python3 calibration_fixture.py "$case" direct kw 16 60 30 > direct_kw_n16_build.json
(cd "$case"
 blockMesh > blockMesh.log 2>&1
 checkMesh > checkMesh.log 2>&1
 grep -q 'Mesh OK' checkMesh.log
 postProcess -func writeCellCentres -time 0 > cellCentres.log 2>&1
 start=$(date +%s.%N)
 LD_PRELOAD="$root/lib/libt11BoundTrace.so" "$root/bin/t11DirectFoam" > solve.log 2>&1
 printf '%s %s\\n' "$start" "$(date +%s.%N)" > wall_seconds_pair.txt
 grep -qx End solve.log
 grep -q LB3_MAX_DIV solve.log)
python3 -c 'import json; from pathlib import Path; from summarize_smoke import read; result=read(Path("cases/direct_kw_n16"),"direct","kw",16); json.dump(result,open("smoke_direct_kw_metrics.json","x"),indent=2,allow_nan=False)'
'''
b.mkdir(mode=0o700)
for v,p in rows:
 q=b/p; q.parent.mkdir(parents=True,exist_ok=True); shutil.copy2(a/p,q)
for p,text in {'calibration_fixture.py':fixture,'run_smoke.sh':s}.items(): (b/p).write_text(text)
card=b/'EXPERIMENT_CARD.md'
with card.open('a') as f:f.write('\n\n③续：CO-b2cf2a86；字典替换仅匹配完整条目，两路四种实际模板先建例和 foamDictionary 读回。只补跑直注 k–ω（64×16，60 步，30/60 检查点；验证模型、冻结 U、两场有限、逐步限幅计数与读场，不判稳态）；旧三种短测不重跑。⑤写定：'+datetime.now().astimezone().isoformat(timespec='seconds')+'。\n')
(b/'SHA256SUMS').write_text(''.join(f'{h(b/p)}  {p}\n' for _,p in rows))
print(b,h(b/'calibration_fixture.py'),h(card))
