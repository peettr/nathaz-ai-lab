"""Stage a new CRC smoke root; never compile or run a solver here."""
from pathlib import Path
import hashlib
import re
import shutil
import sys

ROOT = Path('/groups/kareem/[用户]/L22_6/L22_6_T11_private/cal_active_4f726757')
OLD = ROOT / 'smoke_20261201_01'
NEW = ROOT / 'smoke_bound_20261201_01'
CPP = r'''
#include "bound.H"
#include "volFields.H"
#include <cmath>
#include <cstdlib>
#include <dlfcn.h>
#include <cstdio>

Foam::volScalarField& Foam::bound(volScalarField& f, const dimensionedScalar& lo)
{
    using Fn = volScalarField& (*)(volScalarField&, const dimensionedScalar&);
    static const auto original = reinterpret_cast<Fn>(dlsym(RTLD_NEXT,
        "_ZN4Foam5boundERNS_14GeometricFieldIdNS_12fvPatchFieldENS_7volMeshEEERKNS_11dimensionedIdEE"));
    if (!original) { std::fprintf(stderr, "T11_BOUND: missing original bound\n"); std::exit(41); }
    if (f.name() != "k" && f.name() != "omega") return original(f, lo);
    const auto& raw = f.primitiveField();
    label bad = 0, badPatch = 0;
    forAll(raw, i) if (!std::isfinite(raw[i])) ++bad;
    forAll(f.boundaryField(), j)
    {
        const auto& patch = f.boundaryField()[j];
        forAll(patch, i) if (!std::isfinite(patch[i])) ++badPatch;
    }
    if (bad || badPatch)
    {
        std::fprintf(stderr, "T11_BOUND_FAIL step=%d field=%s cells=%d bad=%d badPatch=%d\n",
            int(f.time().timeIndex()), f.name().c_str(), int(raw.size()), int(bad), int(badPatch));
        std::exit(42);
    }
    // Avoid copying the whole field on calls where the original bound is a no-op.
    const bool track = min(f).value() < lo.value();
    const scalarField prev(track ? scalarField(raw) : scalarField());
    original(f, lo);
    label changed = 0, afterBad = 0;
    forAll(raw, i)
    {
        if (!std::isfinite(raw[i])) ++afterBad;
        else if (track && prev[i] != raw[i]) ++changed;
    }
    std::fprintf(stderr, "T11_BOUND step=%d field=%s cells=%d preBad=0 postBad=%d changed=%d\n",
        int(f.time().timeIndex()), f.name().c_str(), int(raw.size()), int(afterBad), int(changed));
    if (afterBad) std::exit(43);
    return f;
}
'''
CHECK = r'''
import json
import math
from pathlib import Path
import re

old = json.loads((Path('..') / 'smoke_20261201_01' / 'smoke_metrics.json').read_text())
new = json.loads(Path('smoke_metrics.json').read_text())
summary = {}
pattern = re.compile(r'^T11_BOUND step=(\d+) field=(k|omega) cells=(\d+) preBad=(\d+) postBad=(\d+) changed=(\d+)$', re.M)
for arm in ('fvmodel', 'direct'):
    log = (Path('cases') / arm / 'solve.log').read_text()
    recs = [(int(s), f, int(n), int(pre), int(post), int(c)) for s, f, n, pre, post, c in pattern.findall(log)]
    assert recs and all(n == 1024 and pre == post == 0 and 0 <= c <= n for _, _, n, pre, post, c in recs), arm
    for step in range(1, 31):
        for field in ('k', 'omega'):
            assert sum(s == step and f == field for s, f, *_ in recs) == 1, (arm, step, field)
    assert any(f == 'omega' and c > 0 for _, f, _, _, _, c in recs), arm
    for field in ('U', 'k', 'omega'):
        assert math.isclose(old[arm]['relative_L2'][field], new[arm]['relative_L2'][field], rel_tol=1e-9, abs_tol=1e-12), (arm, field)
    summary[arm] = dict(last_step=[r for r in recs if r[0] == 30], records=len(recs), baseline_metrics_match=True)
print(json.dumps(summary, indent=2))
'''


def write(path, text):
    with path.open('x') as f:
        f.write(text)


def main(card):
    manifest = (OLD / 'SHA256SUMS').read_text().splitlines()
    inputs = []
    for line in manifest:
        digest, name = line.split(maxsplit=1)
        rel = Path(name)
        assert not rel.is_absolute() and '..' not in rel.parts
        assert hashlib.sha256((OLD / rel).read_bytes()).hexdigest() == digest, name
        inputs.append(rel)
    script_name = 'run_full_sst_smoke_4f726757.sh'
    script = (OLD / script_name).read_text()
    assert script.count(str(OLD)) == 2
    script = script.replace(str(OLD), str(NEW)).replace('L22_T11_fullSST_4f726757_smoke', 'L22_T11_fullSST_4f726757_bound')
    anchor = 'test -s lib/libt11MmsSource.so && test -x bin/t11DirectFoam'
    assert script.count(anchor) == 1
    script = script.replace(anchor, anchor + '\n(cd boundTrace && wmake libso) > compile_bound_trace.log 2>&1\ntest -s "$root/lib/libt11BoundTrace.so"')
    for cmd in ('"$root/bin/t11DirectFoam" > solve.log', 'simpleFoam > solve.log'):
        assert script.count(cmd) == 1
        script = script.replace(cmd, 'LD_PRELOAD="$root/lib/libt11BoundTrace.so" ' + cmd)
    script += '\npython3 check_bound_trace.py > bound_trace_metrics.json\n'
    NEW.mkdir(mode=0o700)
    for rel in inputs:
        if rel.name in (script_name, 'EXPERIMENT_CARD_full_sst_4f726757.md'):
            continue
        dest = NEW / rel
        dest.parent.mkdir(exist_ok=True, parents=True)
        shutil.copyfile(OLD / rel, dest)
    (NEW / 'boundTrace' / 'Make').mkdir(parents=True)
    write(NEW / 'boundTrace' / 'boundTrace.C', CPP)
    write(NEW / 'boundTrace' / 'Make' / 'files', 'boundTrace.C\n\nLIB = $(FOAM_USER_LIBBIN)/libt11BoundTrace\n')
    write(NEW / 'boundTrace' / 'Make' / 'options', 'EXE_INC = -I$(LIB_SRC)/finiteVolume/lnInclude -I$(LIB_SRC)/meshTools/lnInclude\nLIB_LIBS = -lfiniteVolume -ldl\n')
    write(NEW / 'check_bound_trace.py', CHECK)
    write(NEW / script_name, script)
    shutil.copyfile(card, NEW / 'EXPERIMENT_CARD_bound_smoke_4f726757.md')
    lines = [f'{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.relative_to(NEW)}' for p in sorted(NEW.rglob('*')) if p.is_file()]
    write(NEW / 'SHA256SUMS', '\n'.join(lines) + '\n')
    print(f'Staged {len(lines)} hashed regular files in {NEW}')


if __name__ == '__main__':
    main(sys.argv[1])
