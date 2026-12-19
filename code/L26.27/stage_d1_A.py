from pathlib import Path
import hashlib
root=Path('/groups/kareem/[用户]/L26_27_CUDSS_20261127')
d=root/'d1'; a=d/'stage_A'
assert not a.exists(), 'stage_A already exists; no overwrite'
s=(d/'job.sh').read_text()
assert '#$ -pe smp 4' in s and 'h_rt=02:15:00,m_mem_free=8G' in s
s=s.replace('#$ -pe smp 4\n','').replace('h_rt=02:15:00,m_mem_free=8G','h_rt=09:00:00,m_mem_free=32G')
s=s.replace('OMP_NUM_THREADS=4 MKL_NUM_THREADS=4 OPENBLAS_NUM_THREADS=1 NUMEXPR_NUM_THREADS=4','OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1').replace('[ "${NSLOTS:-}" = 4 ]','[ "${NSLOTS:-1}" = 1 ]')
s=s.replace('"$RUN/inputs.sha256"','"$RUN/inputs_A.sha256"').replace('"$RUN/run.exitcode"','"$RUN/stage_A/run.exitcode"')
s=s.replace('printf \'D1_STAGE_DONE\\n\'','printf \'D1_STAGE_DONE\\n\' > "$RUN/stage_A/stage_done.txt"')
assert 'inputs_A.sha256' in s and 'stage_A/run.exitcode' in s and 'h_rt=09:00:00,m_mem_free=32G' in s
a.mkdir(); (a/'job.sh').write_text(s)
lines=(d/'inputs.sha256').read_text().splitlines()
assert lines[0].endswith('  d1/job.sh')
lines[0]=hashlib.sha256(s.encode()).hexdigest()+'  d1/stage_A/job.sh'
(d/'inputs_A.sha256').write_text('\n'.join(lines)+'\n')
print('stage_A job',a/'job.sh');print('job_sha256',hashlib.sha256(s.encode()).hexdigest());print('manifest_sha256',hashlib.sha256((d/'inputs_A.sha256').read_bytes()).hexdigest());print('files',len(lines))
