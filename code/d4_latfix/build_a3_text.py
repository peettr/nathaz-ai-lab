"""Convert D4 native-latitude summaries to template text; no LLM call."""
import argparse,hashlib,json,pathlib
p=argparse.ArgumentParser();p.add_argument('--prepared',type=pathlib.Path,required=True);p.add_argument('--out',type=pathlib.Path,required=True);a=p.parse_args()
assert json.loads((a.prepared/'prepare.done').read_text())['count']==58439
assert not a.out.exists();a.out.mkdir(parents=True)
files=sorted(a.prepared.glob('inputs_*.jsonl'));assert len(files)==58
count=0;manifest=[]
for ix,src in enumerate(files):
    dest=a.out/f'template_{ix:03d}.jsonl';h=hashlib.sha256();n=0
    with src.open() as inp,dest.open('x') as out:
        for line in inp:
            row=json.loads(line);assert row['template'] and row['summary']
            text=json.dumps({'initialization':row['initialization'],'template':row['template']},ensure_ascii=False)+'\n'
            out.write(text);h.update(text.encode());n+=1
    assert n>0;count+=n;manifest.append({'file':dest.name,'count':n,'sha256':h.hexdigest()})
    print('TEMPLATE',ix,count,flush=True)
assert count==58439
(a.out/'template_manifest.json').write_text(json.dumps({'count':count,'chunks':manifest,'source':'D4 corrected native-latitude summary'},indent=2))
(a.out/'template.done').write_text(json.dumps({'count':count,'manifest_sha256':hashlib.sha256((a.out/'template_manifest.json').read_bytes()).hexdigest()}))
print('TEMPLATE_DONE',count,flush=True)
