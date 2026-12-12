"""D7 staging, budget and durable output wrapper."""
import hashlib, json, os, pathlib, signal, subprocess, sys, time, traceback
R=pathlib.Path('/content/l2631_d8')

O=R/'out'
conf=pathlib.Path('/root/.config/rclone/rclone.conf'); link=R/'rclone.conf'
remote='gdrive:colab_cache/L26.31/d8_a15b1ca5/final'

def validate_roster(spec):
    seeds=[11,23,37,53,71]
    roster=[(a,s) for a in ('A0','A1','A2','A3','A4') for s in seeds]
    assert spec['arm_seeds']=={a:seeds for a in ('A0','A1','A2','A3','A4')}
    assert spec['swa_epochs']==list(range(31,41)) and spec['cu_cap']==170
    pairs=[tuple(k) for pairs in spec['batches'].values() for k in pairs]
    assert len(pairs)==25 and set(pairs)==set(roster)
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
def main():
    global deadline
    os.chdir(R)
    spec=json.loads((R/'d8_config.json').read_text())
    pairs=spec['batches'][sys.argv[1]]
    deadline=float(sys.argv[2])+int(sys.argv[3])-600
    status={'pairs':pairs,'start_epoch_seconds':time.time(),'runs':[]}
    O.mkdir(exist_ok=False)
    try:
        validate_roster(spec)
        assert all(digest(R/k)==v for k,v in spec['staged_sha256'].items())
        status['gpu']=subprocess.check_output(['nvidia-smi','--query-gpu=name','--format=csv,noheader'],text=True).strip()
        assert status['gpu']=='Tesla T4',status['gpu']
        link.symlink_to(conf)
        os.environ['RCLONE_CONFIG']=str(conf)
        run('bash','-c','set -euo pipefail; V=v1.75.2; F=rclone-$V-linux-amd64.zip; curl -fsSLO https://downloads.rclone.org/$V/$F; curl -fsSL https://downloads.rclone.org/$V/SHA256SUMS | grep " $F$" | sha256sum -c -; unzip -oq "$F"; install -m 755 rclone-$V-linux-amd64/rclone /usr/local/bin/rclone')
        run(sys.executable,'-m','pip','install','--disable-pip-version-check','--quiet','netCDF4')
        run(sys.executable,'-u','stage_weatherbench.py')
        assert json.loads(pathlib.Path('/content/l2631/weatherbench/stage_manifest.json').read_text())==json.loads((R/'stage_manifest_reference.json').read_text())
        for arm,seed in pairs:
            e=R/('embeddings_a3' if arm=='A3' else 'embeddings_llm')
            if arm!='A0' and not e.exists():
                e.mkdir()
                source='d4_latfix_bc99df1f/a3/embeddings' if arm=='A3' else 'd4_latfix/embeddings_l4_v1'
                manifest='d4_a3_embed_manifest.json' if arm=='A3' else 'd4_llm_manifest.json'
                run('rclone','copy','gdrive:colab_cache/L26.31/'+source,e,'--transfers','4','--tpslimit','5','--stats','30s','--stats-one-line')
                m=e/'manifest_final.json'; assert digest(m)==spec['staged_sha256'][manifest]
                chunks=json.loads(m.read_text())['chunks']; assert len(chunks)==115 and sum(x['count'] for x in chunks)==58439
                assert all(digest(e/x['embedding'])==x['embedding_sha256'] for x in chunks)
            print('DISPATCH',arm,seed,time.time(),flush=True)
            prefix=f'{arm.lower()}_seed{seed}'; out=O/prefix; out.mkdir()
            # Unique seed directory and Drive paths; stop on an existing artifact rather than replay.
            existing=subprocess.run(['rclone','lsf',remote,'--files-only','--include',prefix+'_*'],capture_output=True,text=True,timeout=30)
            if existing.returncode not in (0,3) or existing.stdout.strip(): raise RuntimeError(f'cannot establish unique Drive key {prefix}: {existing.returncode}')
            log=O/(prefix+'.log')
            start=time.time()
            with log.open('xb') as stream:
                cmd=[sys.executable,'-u','train_a0_swa.py','--out',out,'--seeds',seed] if arm=='A0' else [sys.executable,'-u','train_conditioned_swa.py','--embed',e,'--mismatch','mismatch_v2.json','--out',out,'--drive',remote,'--arms',arm,'--seeds',seed]
                run('bash','-o','pipefail','-c','log=$1; shift; "$@" 2>&1 | tee "$log"','d7',log,*cmd)
            metric=out/(prefix+'_metrics.json'); progress=out/(prefix+'_progress.json')
            a=json.loads(metric.read_text()); b=json.loads(progress.read_text()); assert a['seed']==b['seed']==seed and a.get('arm','A0').upper()==arm and a['test_years']==[2017,2018] and b['epoch']==b['selected_epoch']==40 and set(a['counts'].values())=={2894}
            assert sum('SWA_UPDATE' in line for line in log.read_text().splitlines())==10
            for f in (metric, progress, log, out/(prefix+'_last.pt')):
                if arm=='A0' or f in (progress,log):
                    run('rclone','copyto',f,remote+'/'+f.name,'--immutable','--transfers','1','--tpslimit','5')
                remote_md5=subprocess.check_output(['rclone','md5sum',remote+'/'+f.name],text=True,timeout=30).split()[0]
                with f.open('rb') as src: assert remote_md5==hashlib.file_digest(src,'md5').hexdigest(), f
            report={'arm':arm,'seed':seed,'gpu':status['gpu'],'wall_seconds':time.time()-start,'sha256':{f.name:digest(f) for f in (metric,progress,log,out/(prefix+'_last.pt'))}}
            (O/(prefix+'_verified.json')).write_text(json.dumps(report,indent=2)); status['runs'].append(report)
        status.update(exit_code=0,state='complete')
    except BaseException:
        traceback.print_exc(); status.update(exit_code=1,state='failed')
    finally:
        link.unlink(missing_ok=True); conf.unlink(missing_ok=True)
        status['end_epoch_seconds']=time.time(); (R/'worker.finished.json').write_text(json.dumps(status,indent=2))
    sys.exit(status['exit_code'])

if __name__=="__main__": main()
