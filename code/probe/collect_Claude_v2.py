import csv
import json
import re
from collections import Counter
from pathlib import Path

p = Path(__file__).resolve().parent

def read(path):
    return json.loads(path.read_text())

with (p/'probe_levels_partial.csv').open(newline='') as f:
    reader = csv.DictReader(f)
    rows = list(reader)
    fields = reader.fieldnames + ['analysis_role', 'grade_path', 'errors_json']
assert len(rows) == 8 and len({r['session'] for r in rows}) == 8
jobs = {j['id']:j for j in map(json.loads, (p/'submission_R1.jsonl').read_text().splitlines())}
for r in rows:
    path = f"{r['session']}/grade_R1.json"
    g = read(p/path)
    assert g['level'] == r['final_level'] and g['status'] == r['status'] == 'scored'
    j = jobs[r['session']]
    assert j['registered']
    r.update(crc_job=j['job'], analysis_role='main', grade_path=path, errors_json=json.dumps(g['errors'], separators=(',', ':')))

for k, repeat in [('W_b1',False),('W_b2',False),('N_b1',False),('N_b2',True),('N_b2',False)]:
    sid = 'claude_'+k
    orig = k == 'N_b2' and not repeat
    d = p/sid/('repeat_20261130' if repeat else '')
    receipt = d/'rcjob_success.receipt' if repeat else p/f'rcjob_Claude_{k}_20261130.receipt'
    job = re.search(r'已登记：CRC 作业 (\d+)', receipt.read_text())[1]
    a = read(d/'R1_attempt1.json')
    m = read(d/'R1_attempt1_meta.json')
    gpath = d/'grade_R1.json'
    g = read(gpath)
    assert g['status'] == 'scored' and a['ok'] and len(a['model']) == 1
    if repeat:
        assert not a['tools_used'] and not a['tool_evidence'] and not a['truncated_continuation']
    note = ('工具标志；截断续写；平台核查未调用工具；仅作敏感性替换' if orig else
            '同一题面新会话重跑；无工具证据；主分析' if repeat else '')
    rows.append(dict(session=sid, round=1, final_level=g['level'], deliverable='yes', model_version=a['model'][0],
        duration_s=a['elapsed_s'], input_tokens=[已隐去]'input_tokens'], output_tokens=[已隐去]'output_tokens'],
        total_tokens=[已隐去]'input_tokens']+a['output_tokens'], max_sigma_q_error=g['max_absolute_error']['sigma_q'],
        max_sigma_stroke_error=g['max_absolute_error']['sigma_stroke'], status=g['status'], note=note,
        crc_job=job, generation_date=m['started_at'][:10], analysis_role='sensitivity_original' if orig else 'main',
        grade_path=str(gpath.relative_to(p)), errors_json=json.dumps(g['errors'], separators=(',', ':'))))
main = [r for r in rows if r['analysis_role'] == 'main']
expected = {f'{model}_{cond}_b{i}' for model in ('gpt','gemini','claude') for cond in ('W','N') for i in (1,2)}
assert len(main) == 12 and {r['session'] for r in main} == expected and len(rows) == 13
out = p/'probe_levels_v2.csv'
with out.open('x', newline='', encoding='utf-8') as f:
    writer = csv.DictWriter(f, fields)
    writer.writeheader()
    writer.writerows(rows)
with out.open(newline='', encoding='utf-8') as f:
    checked = list(csv.DictReader(f))
assert len(checked) == 13
print(out, Counter((r['analysis_role'], r['generation_date'], r['model_version'], r['final_level']) for r in checked))
for r in checked:
    if r['session'].startswith('claude'):
        print(r['session'],r['analysis_role'],r['model_version'],r['final_level'],r['crc_job'])
