#!/usr/bin/env python3
"""Prepare the immutable B6b run after d0b source/build copy completes."""
from pathlib import Path
import hashlib, shutil
R = Path('/groups/kareem/[用户]/L26_27_CUDSS_20261127')
D = R / 'd1/stage_B6b'
old = R / 'd0b'
source, build = D/'os/source', D/'os/build'
assert (build/'OpenSees').is_file() and (source/'CMakeLists.txt').is_file()
target = source/'SRC/system_of_eqn/linearSOE/sparseSYM/SymSparseLinSolver.cpp'
original = old/'source/SRC/system_of_eqn/linearSOE/sparseSYM/SymSparseLinSolver.cpp'
assert hashlib.sha256(target.read_bytes()).digest() == hashlib.sha256(original.read_bytes()).digest()
patched = R/'d1/stage_B6/source/SRC/system_of_eqn/linearSOE/sparseSYM/SymSparseLinSolver.cpp'
shutil.copy2(patched, target)
# Preserve copied d0b cache, but replace its internal d0b references so CMake can regenerate in B6b.
cache = build/'CMakeCache.txt'
s = cache.read_text()
assert 'CMAKE_HOME_DIRECTORY:INTERNAL='+str(old/'source') in s
s2 = s.replace(str(old/'source'), str(source)).replace(str(old/'build'), str(build))
# Eigen is not part of source/build copy. Keep read-only original Eigen module path.
cache.write_text(s2)
(D/'cache_path_changes.txt').write_text('Copied d0b cache: replaced only source/build absolute prefixes; Eigen paths still point to read-only d0b/eigen.\n'
    + '\n'.join(x for x,y in zip(s.splitlines(), s2.splitlines()) if x!=y)+'\n')
shutil.copytree(R/'d1/stage_B6/Model2_run', D/'Model2_run')
for filename in ('post_B6.py',):
    shutil.copy2(R/'d1/stage_B6'/filename, D/filename)
script = (R/'d1/stage_B6/job_B6.sh').read_text()
script = script.replace('stage_B6', 'stage_B6b').replace('L2627_D1B6','L2627_D1B6b')
script = script.replace('cmake --build "$RUN/build_fresh" --target OpenSees -j1 > "$RUN/build.log" 2>&1\n','')
script = script.replace('BIN="$RUN/build_fresh/OpenSees"','BIN="$RUN/os/build/OpenSees"')
script = script.replace('inputs_B6.sha256', 'inputs_B6b.sha256')
# The copied executable is pre-patch: require a newer, incrementally linked binary.
script = script.replace('test -x "$BIN"', 'test -x "$BIN"\ntest "$BIN" -nt "$RUN/os/source/SRC/system_of_eqn/linearSOE/sparseSYM/SymSparseLinSolver.cpp"')
assert 'inputs_B6.sha256' not in script and 'build_fresh' not in script
(D/'job_B6b.sh').write_text(script)
(D/'job_B6b.sh').chmod(0o755)
# List only immutable, direct runtime inputs. Generated logs/timer/export are not inputs.
# Rebuild changes OpenSees bytes; freeze its hash only after incremental linking.
inputs = [target, D/'job_B6b.sh', D/'post_B6.py', *(D/'Model2_run').iterdir()]
manifest = '\n'.join(hashlib.sha256(p.read_bytes()).hexdigest()+'  '+str(p.relative_to(D)) for p in sorted(inputs) if p.is_file())+'\n'
(D/'inputs_B6b.sha256').write_text(manifest)
print('STAGED', D, 'files', len(manifest.splitlines()), 'binary', build/'OpenSees')
