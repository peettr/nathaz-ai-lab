import hashlib, json, os, pathlib, subprocess, sys, time
R=pathlib.Path('/content/d4_a2_ebfef394')
E=R/'embeddings'

def sha(p):
    with p.open('rb') as f: return hashlib.file_digest(f,'sha256').hexdigest()
def run(argv, timeout=None):
    print('PHASE',argv[0],time.time(),flush=True)
    subprocess.run(argv,cwd=R,check=True,timeout=timeout)

started=time.time()
try:
    assert sha(R/'train_d3.py')=='ee3cbd96cd15426abb5812f12ae709308c07a0d32aa4281ff847ad7ce9e5cabd'
    assert sha(R/'mismatch_v2.json')=='947e5f8f51a5050a0beb3614578b6b866470962e2394329ffb6cf9245aeb17dc'
    assert subprocess.check_output(['nvidia-smi','--query-gpu=name','--format=csv,noheader'],text=True).strip()=='Tesla T4'
    run([sys.executable,'-m','pip','install','netCDF4'],300)
    run([sys.executable,'-u',str(R/'stage_weatherbench.py')],3600)
    assert pathlib.Path('/content/l2631/weatherbench/stage.done').is_file()
    E.mkdir()
    run(['rclone','copy','gdrive:colab_cache/L26.31/d4_latfix/embeddings_l4_v1/',str(E),'--config',str(R/'rclone.conf'),'--transfers','4','--tpslimit','5','--stats','30s','--stats-one-line'],1200)
    assert sha(E/'manifest_final.json')=='4a16ee7763f17d687b9abaeabaf8405461ec828b41439cf8d7b4dfd24c57959b'
    d=json.loads((E/'manifest_final.json').read_text()); assert len(d['chunks'])==115 and sum(x['count'] for x in d['chunks'])==58439
    for x in d['chunks']: assert sha(E/x['embedding'])==x['embedding_sha256'],x['embedding']
    print('INPUTS_VERIFIED',time.time(),flush=True)
    run([sys.executable,'-u',str(R/'train_d3.py'),'--embed',str(E),'--mismatch',str(R/'mismatch_v2.json'),'--out',str(R/'out'),'--drive','gdrive:colab_cache/L26.31/d4_latfix/ebfef394/a2_checkpoints','--arms','A2','--seeds','11','23','37'],max(1,16.75*3600-(time.time()-started)))
    files=sorted((R/'out').glob('a2_seed??_metrics.json')); assert len(files)==3
    (R/'a2.done').write_text(json.dumps({p.name:sha(p) for p in files}))
except BaseException as e:
    (R/'failure.json').write_text(json.dumps({'type':type(e).__name__,'message':str(e),'elapsed_h':(time.time()-started)/3600}))
    raise

finally:
    (R/'rclone.conf').unlink(missing_ok=True)
    pathlib.Path('/root/.config/rclone/rclone.conf').unlink(missing_ok=True)
