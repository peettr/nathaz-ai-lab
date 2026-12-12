"""A3-only embeddings from corrected templates; llm slot is an unused placeholder.
This file must NEVER be used to train A1/A2. train_d3.py reads only template for A3.
"""
import argparse,hashlib,json,pathlib,subprocess
import numpy as np
from sentence_transformers import SentenceTransformer

def digest(p):
 h=hashlib.sha256()
 with p.open('rb') as f:
  for b in iter(lambda:f.read(4*1024*1024),b''):h.update(b)
 return h.hexdigest()

def archive(p,dest,conf):
 q=subprocess.run(['rclone','lsjson',dest,'--config',str(conf)],capture_output=True,text=True)
 if q.returncode==0: raise RuntimeError('target already exists '+dest)
 subprocess.run(['rclone','copyto',str(p),dest,'--config',str(conf),'--tpslimit','5'],check=True)
 q=subprocess.run(['rclone','lsjson',dest,'--config',str(conf)],capture_output=True,text=True,check=True)
 assert json.loads(q.stdout)[0]['Size']==p.stat().st_size
 print('ARCHIVED',p.name,digest(p),flush=True)

p=argparse.ArgumentParser();p.add_argument('--text',type=pathlib.Path,required=True);p.add_argument('--out',type=pathlib.Path,required=True);p.add_argument('--drive',required=True);p.add_argument('--config',type=pathlib.Path,required=True);a=p.parse_args()
assert json.loads((a.text/'template.done').read_text())['count']==58439
files=sorted(a.text.glob('template_*.jsonl'));assert len(files)==58
assert not a.out.exists();a.out.mkdir(parents=True)
model=SentenceTransformer('sentence-transformers/all-MiniLM-L6-v2',device='cuda');model.eval()
count=0;manifest=[]
for ix,src in enumerate(files):
 rows=[json.loads(line) for line in src.open()];assert rows
 for j in range(0,len(rows),512):
  sub=rows[j:j+512];dest=a.out/f'text_{len(manifest):04d}_embeddings.npz'
  vec=model.encode([r['template'] for r in sub],batch_size=256,convert_to_numpy=True,show_progress_bar=False).astype('f4')
  assert vec.shape==(len(sub),384) and np.isfinite(vec).all()
  with dest.open('xb') as f:np.savez_compressed(f,llm=vec,template=vec,initialization=np.array([r['initialization'] for r in sub]))
  archive(dest,a.drive+'/'+dest.name,a.config)
  manifest.append({'embedding':dest.name,'embedding_sha256':digest(dest),'count':len(sub),'llm_slot':'UNUSED A3-only placeholder; do not use for A1/A2'})
  count+=len(sub);print('EMBED',len(manifest),count,flush=True)
assert len(manifest)==115 and count==58439
m=a.out/'manifest_final.json';m.write_text(json.dumps({'count':count,'chunks':manifest,'model':'sentence-transformers/all-MiniLM-L6-v2','arm':'A3-only'},indent=2))
archive(m,a.drive+'/'+m.name,a.config)
(a.out/'embedding.done').write_text(json.dumps({'count':count,'manifest_sha256':digest(m)}))
print('EMBED_DONE',count,flush=True)
