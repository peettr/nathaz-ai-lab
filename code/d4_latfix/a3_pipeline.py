"""A3-only resumed workflow. Never reruns a completed stage; Drive archive before done."""
import hashlib,json,os,pathlib,subprocess,sys,time
R=pathlib.Path('/content/d4_a3'); W=pathlib.Path('/content/l2631/weatherbench')
assert (W/'stage.done').exists()
assert (R/'rclone.conf').exists()
conf=R/'rclone.conf'; root='gdrive:colab_cache/L26.31/d4_latfix_bc99df1f/a3'

def sha(p):
 h=hashlib.sha256()
 with p.open('rb') as f:
  for b in iter(lambda:f.read(4*1024*1024),b''):h.update(b)
 return h.hexdigest()
def command(name,parts):
 log=R/(name+'.log')
 with log.open('x') as f:
  p=subprocess.Popen(parts,cwd=str(R),stdin=subprocess.DEVNULL,stdout=f,stderr=subprocess.STDOUT,env={**os.environ,'RCLONE_CONFIG':str(conf)})
  rc=p.wait()
 (R/(name+'.exit')).write_text(str(rc))
 if rc: raise RuntimeError(name+' returned '+str(rc)+'; '+str(log))
 print('STAGE_OK',name,flush=True)
def archive(p,dest):
 q=subprocess.run(['rclone','lsjson',dest,'--config',str(conf)],capture_output=True,text=True)
 if q.returncode==0: raise RuntimeError('existing Drive target '+dest)
 subprocess.run(['rclone','copyto',str(p),dest,'--config',str(conf),'--tpslimit','5'],check=True)
 q=subprocess.run(['rclone','lsjson',dest,'--config',str(conf)],capture_output=True,text=True,check=True)
 assert json.loads(q.stdout)[0]['Size']==p.stat().st_size
 print('ARCHIVE',p.name,sha(p),flush=True)

if not (R/'prepared/prepare.done').exists():
 assert not (R/'prepared').exists()
 command('prepare',[sys.executable,'-u',str(R/'prepare_full_v2.py'),'--root',str(W),'--out',str(R/'prepared')])
assert json.loads((R/'prepared/prepare.done').read_text())['count']==58439
if not (R/'template/template.done').exists():
 assert not (R/'template').exists()
 command('template',[sys.executable,'-u',str(R/'build_a3_text.py'),'--prepared',str(R/'prepared'),'--out',str(R/'template')])
assert json.loads((R/'template/template.done').read_text())['count']==58439
# Preserve all text on Drive; no public raw-corpus copy to 工作站.
for p in sorted((R/'template').glob('template_*.jsonl'))+[R/'template/template_manifest.json']:
 archive(p,root+'/text/'+p.name)
(R/'template_archive.done').write_text(sha(R/'template/template_manifest.json'))
if not (R/'embeddings/embedding.done').exists():
 assert not (R/'embeddings').exists()
 command('encode',[sys.executable,'-u',str(R/'encode_a3_only.py'),'--text',str(R/'template'),'--out',str(R/'embeddings'),'--drive',root+'/embeddings','--config',str(conf)])
assert json.loads((R/'embeddings/embedding.done').read_text())['count']==58439
command('train',[sys.executable,'-u',str(R/'train_d3.py'),'--embed',str(R/'embeddings'),'--mismatch',str(R/'prepared/mismatch_v2.json'),'--out',str(R/'train'),'--drive',root+'/checkpoints','--arms','A3','--seeds','11','23','37'])
metrics=sorted((R/'train').glob('a3_seed??_metrics.json'))
assert len(metrics)==3
(R/'a3_pipeline.done').write_text(json.dumps({'template_count':58439,'template_manifest_sha256':sha(R/'template/template_manifest.json'),'metrics':{p.name:sha(p) for p in metrics}}))
print('A3_PIPELINE_DONE',flush=True)
