#!/usr/bin/env python3
import hashlib, re, shutil, subprocess
from pathlib import Path
D=Path(__file__).resolve().parent
B=D.parent
U=B/'meshconv4'
H='0.00848609'

def replace(text, old, new):
    assert text.count(old)==1,old
    return text.replace(old,new,1)

def digest(p): return hashlib.sha256(p.read_bytes()).hexdigest()

for grade, hours, ranks in [('medium',4,48),('fine',10,24),('ultrafine',3,48)]:
    src=U if grade=='ultrafine' else B/'meshconv/v2'/grade
    dst=D/grade
    assert not dst.exists(),dst
    subprocess.run(['sha256sum','--quiet','-c','inputs.sha256'],cwd=src,check=True)
    shutil.copytree(src/'case_inputs',dst/'case_inputs')
    for f in ('fvSolution_C1','patch_sa_case.py','build_sa_inlet.py','check_field_boundaries.py','remove_limiter.py','rank_launcher_v5.py','physical_directions.py'):
        shutil.copy2(src/f,dst/f)
    for f in ('harvest.py','mesh_index.py','c2b_driver.py'): shutil.copy2(U/f,dst/f)
    shutil.copy2(D/'layer_coverage.py',dst/'layer_coverage.py')
    sn=(src/'snappyHexMeshDict_B2').read_text()
    sn=replace(sn,'relativeSizes true; layers { roof { nSurfaceLayers 3; } } expansionRatio 1.2; finalLayerThickness 0.3; minThickness 0.1;',f'relativeSizes false; layers {{ "(roof|xneg|xpos|yneg|ypos|bottom|ground)" {{ nSurfaceLayers 5; }} }} expansionRatio 1.2; firstLayerThickness {H}; minThickness 0.00848609;')
    sn=replace(sn,'writeFlags (scalarLevels);','writeFlags (scalarLevels layerFields);')
    (dst/'snappyHexMeshDict_B2').write_text(sn)
    driver=(U/'c2b_driver.py').read_text()
    driver=replace(driver,"assert grade == 'ultrafine' and n>100000","assert grade in ('medium','fine','ultrafine') and n>100000")
    driver=replace(driver,"status('DIRECTIONS_START')\nsequence=[('v1_all',1e-3),('v1_all',3e-3),('v1_all',1e-2)]","status('DIRECTIONS_START')\nsequence=[('v1_all',1e-3)] if grade == 'ultrafine' else []")
    (dst/'c2b_driver.py').write_text(driver)
    p=dst/'mesh_index.py'; p.write_text(replace(p.read_text(),"'grade':'ultrafine'","'grade':__import__('os').environ['MESHCONV_GRADE']"))
    wrapper=(U/'meshconv4.sbatch').read_text()
    wrapper=wrapper[wrapper.index('set -Ee'):]
    platform='tacc' if grade=='ultrafine' else 'crc'
    file='layers.sbatch' if platform=='tacc' else 'layers.qsub'
    wrapper=replace(wrapper,'R=/scratch/04448/[用户]/L26_21_DAFOAM_20261201_meshconv4',f'R='+('/scratch/04448/[用户]/L26_21_DAFOAM_20261207_meshconv_layers' if platform=='tacc' else '/groups/kareem/[用户]/L26_21_DAFOAM_20261207_meshconv_layers/'+grade)+f'\nRANKS={ranks}')
    wrapper=replace(wrapper,'meshconv4.sbatch',file); wrapper=replace(wrapper,'meshconv4.exitcode','layers.exitcode')
    wrapper=replace(wrapper,'harvest.py c2b_driver.py;','harvest.py c2b_driver.py layer_coverage.py;')
    wrapper=replace(wrapper,'run snappyHexMesh -overwrite > logs/snappyHexMesh.log 2>&1','''run snappyHexMesh -overwrite > "$W/snappyHexMesh.log" 2>&1 || { tail -200 "$W/snappyHexMesh.log" > logs/snappyHexMesh_tail.log; exit 32; }
tail -150 "$W/snappyHexMesh.log" > logs/snappyHexMesh_tail.log''')
    wrapper=replace(wrapper,'printf \'{"mesh_cells":%s}\\n\' "$N" > "$C/sample_cells.json"', '''printf '{"mesh_cells":%s}\\n' "$N" > "$C/sample_cells.json"
stage "MESH_CELLS=$N"
python3 "$R/layer_coverage.py" "$C" "$R/logs/layer_coverage.json" || { stage LAYER_COVERAGE_GATE_FAILED; exit 37; }
# Preserve coverage JSON; diagnostic fields are not initial solver fields.
for fld in nSurfaceLayers thickness thicknessFraction; do
  for loc in "$C/0" "$C/constant"; do
    if [[ -f $loc/$fld ]]; then mv "$loc/$fld" "$W/$(basename "$loc")_$fld"; fi
  done
done''')
    wrapper=replace(wrapper,'--env MESHCONV_GRADE=ultrafine',f'--env MESHCONV_GRADE={grade}')
    wrapper=replace(wrapper,'MESH_OK cells=$N ranks=48','MESH_OK cells=$N ranks=$RANKS')
    wrapper=replace(wrapper,'for f in geometry.tar.gz perm.npy.gz meshconv_gradient.npy.gz g1_gate.json g1_adjoint_gate.json meshconv_directions.json c2a_direction_rows.jsonl;', 'for f in geometry.tar.gz perm.npy.gz meshconv_gradient.npy.gz g1_gate.json g1_adjoint_gate.json meshconv_directions.json;')
    if grade=='ultrafine':
        wrapper=replace(wrapper,'(cd returned &&', '[[ -s returned/c2a_direction_rows.jsonl ]]\n(cd returned &&')
        prefix='#!/bin/bash -l\n#SBATCH -J L26_21_layers_ultrafine\n#SBATCH -A [TACC 项目号]\n#SBATCH -p nvdimm\n#SBATCH -N 1\n#SBATCH -n 48\n#SBATCH --ntasks-per-node=48\n#SBATCH -t 03:00:00\n#SBATCH -o slurm-%j.out\n'
    else:
        wrapper=replace(wrapper,'[[ ${SLURM_JOB_NUM_NODES:-} == 1 && ${SLURM_NTASKS:-} == 48 ]]','[[ ${NSLOTS:-0} == 48 ]]')
        wrapper=replace(wrapper,'I=/scratch/04448/[用户]/L26_21_C2b_TACC_20261117_perm_smoke/image/dafoam_v5.1.1.perm.3732881.sif','I=/groups/kareem/[用户]/L26_21_DAFOAM_20261113/img/dafoam_v5.1.1.sif')
        wrapper=replace(wrapper,'set +u\nmodule load tacc-apptainer/1.4.1\nset -u','set -u')
        wrapper=replace(wrapper,'B=${SLURM_TMPDIR:-${TMPDIR:-/tmp}}','B=${TMPDIR:-/tmp}')
        wrapper=wrapper.replace('mpirun -np 48','mpirun -np "$RANKS"').replace('assert c.size==48 and c.allreduce(1)==48; print("MPI_OK 48")','import os; n=int(os.environ["LAYERS_RANKS"]); assert c.size==n and c.allreduce(1)==n; print("MPI_OK",n)').replace(f'--env MESHCONV_GRADE={grade}',f'--env LAYERS_RANKS="$RANKS",MESHCONV_GRADE={grade}')
        prefix=f'#!/bin/bash\n#$ -N L26_21_layers_{grade}\n#$ -cwd\n#$ -j y\n#$ -q hpc@d24cepyc0*\n#$ -pe mpi-48 48\n#$ -l m_mem_free=2560M\n#$ -hard -l hostname=!d24cepyc154*&!d24cepyc161*&!d24cepyc162*\n#$ -l h_rt={hours:02d}:00:00\n'
    (dst/file).write_text(prefix+wrapper)
    manifest=[p for p in dst.rglob('*') if p.is_file()]
    (dst/'inputs.sha256').write_text(''.join(f'{digest(p)}  {p.relative_to(dst)}\n' for p in sorted(manifest)))
    print(grade,digest(dst/'snappyHexMeshDict_B2'),digest(dst/file))
