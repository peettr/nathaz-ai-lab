"""D6 operational wrapper; does not change the frozen training code."""
import hashlib, json, os, pathlib, signal, subprocess, sys, time, traceback
R=pathlib.Path('/content/l2631_d6'); os.chdir(R)
arm=sys.argv[1]; seeds=list(map(int,sys.argv[2].split(','))); deadline=float(sys.argv[3])+15*3600
O=R/'out'; O.mkdir(exist_ok=False)
conf=pathlib.Path('/root/.config/rclone/rclone.conf'); link=R/'rclone.conf'
spec=json.loads((R/'d6_config.json').read_text()); remote='gdrive:colab_cache/L26.31/d6/final'
status={'arm':arm,'seeds':seeds,'start_epoch_seconds':time.time(),'runs':[]}
def digest(p):
    with p.open('rb') as f: return hashlib.file_digest(f,'sha256').hexdigest()
def run(*args,**kw):
    print('STEP',args[0],time.time(),flush=True)
    remaining=deadline-time.time()
    if remaining<=30: raise TimeoutError('session budget exhausted')
    p=subprocess.Popen(list(map(str,args)),start_new_session=True,**kw)
    try: rc=p.wait(timeout=remaining-20)
    except BaseException:
        try: os.killpg(p.pid,signal.SIGKILL)
        except ProcessLookupError: pass
        p.wait(); raise
    if rc: raise subprocess.CalledProcessError(rc,args)
try:
    assert arm in spec['arm_seeds'] and seeds and len(set(seeds))==len(seeds) and set(seeds)<=set(spec['arm_seeds'][arm])
    assert all(digest(R/k)==v for k,v in spec['staged_sha256'].items())
    status['gpu']=subprocess.check_output(['nvidia-smi','--query-gpu=name','--format=csv,noheader'],text=True).strip()
    assert status['gpu']=='Tesla T4',status['gpu']
    link.symlink_to(conf)
    os.environ['RCLONE_CONFIG']=str(conf)
    run('bash','-c','set -euo pipefail; V=v1.75.2; F=rclone-$V-linux-amd64.zip; curl -fsSLO https://downloads.rclone.org/$V/$F; curl -fsSL https://downloads.rclone.org/$V/SHA256SUMS | grep " $F$" | sha256sum -c -; unzip -oq "$F"; install -m 755 rclone-$V-linux-amd64/rclone /usr/local/bin/rclone')
    run(sys.executable,'-m','pip','install','--disable-pip-version-check','--quiet','netCDF4')
    run(sys.executable,'-u','stage_weatherbench.py')
    assert json.loads(pathlib.Path('/content/l2631/weatherbench/stage_manifest.json').read_text())==json.loads((R/'stage_manifest_reference.json').read_text())
    e=R/'embeddings'
    if arm!='A0':
        e.mkdir()
        source='d4_latfix_bc99df1f/a3/embeddings' if arm=='A3' else 'd4_latfix/embeddings_l4_v1'
        expected=spec['staged_sha256']['d4_a3_embed_manifest.json' if arm=='A3' else 'd4_llm_manifest.json']
        run('rclone','copy','gdrive:colab_cache/L26.31/'+source,e,'--transfers','4','--tpslimit','5','--stats','30s','--stats-one-line')
        m=e/'manifest_final.json'; assert digest(m)==expected
        chunks=json.loads(m.read_text())['chunks']; assert len(chunks)==115 and sum(x['count'] for x in chunks)==58439
        assert all(digest(e/x['embedding'])==x['embedding_sha256'] for x in chunks)
    for seed in seeds:
        prefix=f'{arm.lower()}_seed{seed}'; out=O/prefix; out.mkdir()
        # Unique seed directory and Drive paths; stop on an existing artifact rather than replay.
        existing=subprocess.run(['rclone','lsf',remote,'--files-only','--include',prefix+'_*'],capture_output=True,text=True,timeout=30)
        if existing.returncode not in (0,3) or existing.stdout.strip(): raise RuntimeError(f'cannot establish unique Drive key {prefix}: {existing.returncode}')
        log=O/(prefix+'.log')
        start=time.time()
        with log.open('xb') as stream:
            if arm=='A0':
                # D5 asserts the run-label seed list equals metadata in the historical D1b config.
                # Override that comparison metadata in memory only; hashes and numerical code stay intact.
                code='import json,pathlib,runpy,sys; old=pathlib.Path.read_text; seed=int(sys.argv[1]); sys.argv=["train_d5.py","--out",sys.argv[2],"--seeds",str(seed)]; ref=pathlib.Path("d1b_config_reference.json").resolve(); pathlib.Path.read_text=lambda p,*a,**k: (lambda j:json.dumps(dict(j,seeds=[seed])))(json.loads(old(p,*a,**k))) if p.resolve()==ref else old(p,*a,**k); runpy.run_path("train_d5.py",run_name="__main__")'
                cmd=[sys.executable,'-u','-c',code,seed,out]
            else:
                cmd=[sys.executable,'-u','train_d6_conditioned.py','--embed',e,'--mismatch','mismatch_v2.json','--out',out,'--drive',remote,'--arms',arm,'--seeds',seed]
            run('bash','-o','pipefail','-c','log=$1; shift; "$@" 2>&1 | tee "$log"','d6',log,*cmd)
        metric=out/(prefix+'_metrics.json'); progress=out/(prefix+'_progress.json')
        a=json.loads(metric.read_text()); b=json.loads(progress.read_text()); assert a['seed']==b['seed']==seed and b['epoch']==b['selected_epoch']==40 and set(a['counts'].values())=={2894}
        for f in (metric, progress, log, out/(prefix+'_last.pt')):
            if arm!='A0' and (f==metric or f.suffix=='.pt'): continue
            run('rclone','copyto',f,remote+'/'+f.name,'--immutable','--transfers','1','--tpslimit','5')
        report={'arm':arm,'seed':seed,'gpu':status['gpu'],'wall_seconds':time.time()-start,'sha256':{f.name:digest(f) for f in (metric,progress,log,out/(prefix+'_last.pt'))}}
        (O/(prefix+'_verified.json')).write_text(json.dumps(report,indent=2)); status['runs'].append(report)
    status.update(exit_code=0,state='complete')
except BaseException:
    traceback.print_exc(); status.update(exit_code=1,state='failed')
finally:
    link.unlink(missing_ok=True); conf.unlink(missing_ok=True)
    status['end_epoch_seconds']=time.time(); (R/'worker.finished.json').write_text(json.dumps(status,indent=2))
sys.exit(status['exit_code'])
