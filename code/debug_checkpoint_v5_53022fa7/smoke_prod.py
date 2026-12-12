import gzip
import hashlib
import json
import os
import re
import shutil
import subprocess as sp
import sys
import tarfile
import tempfile
from decimal import Decimal as D
from pathlib import Path

from run_replica_segment import AVERAGES, restart_precision

START = D('242.469536962')
INTERVAL = D('0.018')
END = START + 10 * INTERVAL
ST_FOR_CADENCE = '277.7777777777777777777777778'  # test-only, not measured St
RANKS = [f'processor{i}' for i in range(48)]
CAP = 50_000_000
FLOOR = 450_000_000_000


def verify(ok, what):
    if not ok:
        raise RuntimeError(str(what))


def sha(path):
    digest = hashlib.sha256()
    with path.open('rb') as f:
        for data in iter(lambda: f.read(4 * 1024 * 1024), b''):
            digest.update(data)
    return digest.hexdigest()


def restore(archive, out):
    out.mkdir()
    with tarfile.open(archive) as tf:
        seen = set()
        for m in tf.getmembers():
            verify(m.name not in seen and (out/m.name).resolve().is_relative_to(out)
                   and (m.isfile() or m.isdir()), m.name)
            seen.add(m.name)
        tf.extractall(out)


def weights(case, literal):
    result = {}
    for rank in RANKS:
        folder = case/rank/literal
        for field in ('U', 'p', 'nuTilda', 'nut', 'phi', 'uniform/time', 'delta',
                      'IDDESDeltaPaper.fd', *AVERAGES):
            verify(any(p.is_file() and p.stat().st_size > 0 for p in
                       (folder/field, folder/(field+'.gz'))), (rank, literal, field))
        p = folder/AVERAGES[-1]
        text = p.read_text() if p.is_file() else gzip.open(str(p)+'.gz', 'rt').read()
        result[rank] = {}
        for field in ('U', 'p'):
            block = re.search(r'(?ms)^\s*'+field+r'\s*\{([^{}]*?)\}', text)
            verify(block, (rank, field, 'state absent'))
            match = re.search(r'\btotalTime\s+([\d.Ee+-]+)\s*;', block[1])
            verify(match and D(match[1]).is_finite(), (rank, field, 'totalTime absent'))
            result[rank][field] = match[1]
    return result


def transfer(root, files):
    for src in files:
        count = src.stat().st_size
        used = int(sp.check_output(['du','-sb',str(root)]).split()[0])
        verify(count <= 2_000_000 and used + count + 1_000_000 <= CAP and
               shutil.disk_usage('/groups/kareem').free >= 420_000_000_000 + count + 1_000_000,
               'debug evidence publication cap')
        with src.open('rb') as a, (root/src.name).open('xb') as b:
            shutil.copyfileobj(a,b)


def experiment(root, work):
    cfg = json.loads((root/'chain.json').read_text())
    verify(cfg['root'] == str(root) and D(cfg['discard20_time']) == START, 'wrong input')
    mesh, initial = work/'mesh', work/'initial'
    for out, key, members in (
        (mesh, 'mesh', [f'{r}/{k}' for r in RANKS for k in ('constant','0')]),
        (initial, 'discard20', [f'{r}/{cfg["discard20_time"]}' for r in RANKS]),
    ):
        out.mkdir()
        source = Path(cfg[key])
        verify(sha(source) == cfg[key+'_sha'], (key, 'input digest mismatch'))
        sp.run(['tar','--no-same-owner','--no-same-permissions','-xf',str(source),'-C',str(out),'--',*members],check=True)
    def phase(label, source, flag):
        ev = work/label; ev.mkdir()
        env = dict(os.environ,A3_EVIDENCE_ROOT=str(ev),W2_PROGRESS=str(ev/'progress.log'),
                   A3_FULL_ROOT_CAP='2500000000')
        args = [sys.executable, '-u', str(root/'run_replica_segment.py'),
                str(root/'A4_r2'/label), str(mesh), str(source), str(ev/'read1.tar'),
                '--shared-filesystem','/groups/kareem','--group-floor',str(FLOOR),
                '--return-cap','1000000000','--rolling-st-ref',ST_FOR_CADENCE,flag]
        log=work/(label+'.wrapper.log')
        with log.open('xb') as f:
            rc=sp.run(args, stdout=f, stderr=sp.STDOUT, env=env).returncode
        return rc, ev, log
    rc, first, first_log = phase('first',initial,'--smoke-stop-after-publish')
    verify(rc != 0 and 'intentional diagnostic termination after verified rolling checkpoint' in first_log.read_text(),
           'first phase did not take expected post-publication stop')
    interrupted=json.loads((first/'first.launcher.json').read_text())
    verify(interrupted['returncode'] != 0, 'launcher did not record interruption')
    archive=first/'read1_latest_checkpoint.tar'; restored=work/'restored'; restore(archive,restored)
    literal=json.loads((restored/'checkpoint.json').read_text())['time']
    verify(abs(D(literal)-START-INTERVAL)<D('1e-8'), (literal,'unexpected cadence'))
    journal=[json.loads(x) for x in (first/'publication.events.jsonl').read_text().splitlines()]
    pauses=[x for x in journal if x['event']=='paused' and x['name']==archive.name]
    receipts=[x for x in journal if x['event']=='published' and x['name']==archive.name]
    verify(len(pauses)==1 and len(receipts)==1 and receipts[0]['monotonic']>=pauses[0]['retry_at'], 'pause/retry not observed')
    receipt=receipts[0]
    verify(receipt['sha256']==sha(archive) and receipt['bytes']==archive.stat().st_size, 'checkpoint readback mismatch')
    before=weights(restored,literal)
    rc, resumed, log=phase('resume',restored,'--resume')
    verify(rc == 0, 'resume wrapper returned nonzero')
    restart=json.loads((resumed/'resume.restart_control.json').read_text())
    step=json.loads((resumed/'resume.first_progress.json').read_text())
    verify(restart['startTime']==literal and restart['timePrecision']==restart_precision(literal)
           and D(step['observed_solver_time'])>D(literal), 'restart literal or first step mismatch')
    steps=json.loads((resumed/'resume.steps.json').read_text())
    verify(steps['completed_steps']>=30 and steps['launcher_rc']==0, steps)
    end=json.loads(log.read_text().splitlines()[-1])['time']
    verify(abs(D(end)-END)<D('1e-8'), end)
    final=work/'final'; restore(resumed/'read1.tar',final)
    after=weights(final,end)
    for rank in RANKS:
        for field in ('U','p'):
            b, a = D(before[rank][field]), D(after[rank][field])
            verify(abs(b-(D(literal)-START)) < D('1e-7') and
                   abs((a-b)-(D(end)-D(literal))) < D('1e-7'), (rank,field,b,a))
    probe_keys=('shearU','sideCpV12a','midCpCf','fourRingCp','correlationCp','inletP')
    probe_counts={}
    for key in probe_keys:
        streams=[x for x in (final/'postProcessing'/key).glob('*/*') if x.is_file()]
        verify(streams,(key,'missing stream'))
        for stream in streams:
            ts=[D(x.split()[0]) for x in stream.read_text().splitlines() if x.strip() and not x.lstrip().startswith('#')]
            verify(len(ts)>=3 and all(D('0.037')<=b-a<=D('0.043') for a,b in zip(ts,ts[1:])),(key,stream.name,ts))
            verify(ts[0] <= START+D('0.043') and ts[-1] >= END-D('0.043'),(key,ts))
            probe_counts[str(stream.relative_to(final))]=len(ts)
    summary=dict(pause=pauses[0], probe_counts=probe_counts,pass_gate=True, ranks=len(RANKS), publication=receipt,
                 interrupted_launcher=interrupted, restart=restart, first_resumed_step=step,
                 final_time=end, resume_steps=steps, weights_before=before, weights_after=after)
    (work/'smoke.json').write_text(json.dumps(summary,indent=2)+'\n')
    print(json.dumps({'pass_gate':True,'restart':literal,'end':end,'steps':steps}))


def main():
    root=Path.cwd()
    with tempfile.TemporaryDirectory(prefix='a4-v4-prod-',dir=os.environ['TMPDIR']) as d:
        work=Path(d)
        try:
            experiment(root,work)
        finally:
            evidence=[p for p in work.glob('*.log') if p.is_file()]
            if (work/'smoke.json').is_file(): evidence.append(work/'smoke.json')
            for phase in ('first','resume'):
                if (work/phase/'publication.events.jsonl').is_file(): 
                    journal_copy = work/(phase+'.publication.events.jsonl')
                    shutil.copyfile(work/phase/'publication.events.jsonl', journal_copy)
                    evidence.append(journal_copy)
                evidence.extend(p for p in (work/phase).glob(f'{phase}.*')
                                if p.is_file() and p.suffix in ('.log','.json','.txt'))
            transfer(root,evidence)


if __name__ == '__main__':
    main()
