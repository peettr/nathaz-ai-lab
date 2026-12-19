#!/usr/bin/env python3
"""Write CRC GPU submission drafts in a fresh internal-only root."""
from pathlib import Path
R=Path('/groups/kareem/[用户]/L26_27_CUDSS_20261127/d1/stage_D3c')
for gpu, wall in [('a100','02:00:00'),('h100','01:00:00')]:
    s=f'''#!/bin/bash
#$ -S /bin/bash
#$ -cwd
#$ -N L2627_D3c_{gpu}
#$ -q gpu@qa-{gpu}-*
#$ -l gpu_card=1,h_rt={wall},m_mem_free=16G
#$ -pe smp 4
#$ -j y
set -uo pipefail
cd {R}
module load cuda/12.1 python/3.12.15
export OMP_NUM_THREADS=4 OPENBLAS_NUM_THREADS=4 MKL_NUM_THREADS=4
export PYTHONDONTWRITEBYTECODE=1
export CUDA_VISIBLE_DEVICES="${{CUDA_VISIBLE_DEVICES:-0}}"
{R}/venv/bin/python3 {R}/scripts/d3c_benchmark.py --c3 /groups/kareem/[用户]/L26_27_CUDSS_20261127/d1/stage_C3/matrices_v2 --c4 /groups/kareem/[用户]/L26_27_CUDSS_20261127/d1/stage_C4/regularized --out {R}/results_{gpu}
rc=$?
printf '%s\\n' "$rc" > {R}/run_{gpu}.exitcode
exit "$rc"
'''
    p=R/f'job_{gpu}.sh'
    assert not p.exists(),p
    p.write_text(s)
    print(p)
