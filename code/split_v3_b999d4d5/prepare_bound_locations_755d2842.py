"""Print an instrumented boundTrace.C, without editing any existing file.
Use on the fvModel diagnostic copy only. time().value() is the absolute
iteration label for these deltaT=1 cases, even when timeIndex restarts.
"""
import argparse
from pathlib import Path

ANCHOR = '    std::fprintf(stderr, "T11_BOUND step=%d field=%s cells=%d preBad=0 postBad=%d changed=%d\\n",'
PAYLOAD = '''    const scalar t = f.time().value();
    const int absolute = static_cast<int>(t + 0.5);
    if (absolute > 0 && absolute % 12000 == 0 && changed)
    {
        const auto& cc = f.mesh().C().primitiveField();
        forAll(raw, i)
        {
            if (track && std::isfinite(raw[i]) && prev[i] != raw[i])
            {
                std::fprintf(stderr,
                    "T11_BOUND_CELL time=%d field=%s cell=%d x=%.17g y=%.17g z=%.17g before=%.17g after=%.17g\\n",
                    absolute, f.name().c_str(), int(i), double(cc[i].x()), double(cc[i].y()),
                    double(cc[i].z()), double(prev[i]), double(raw[i]));
            }
        }
    }
'''

def instrument(source):
    if source.count(ANCHOR) != 1 or 'T11_BOUND_CELL' in source:
        raise ValueError('boundTrace input not unique or already instrumented')
    return source.replace(ANCHOR, PAYLOAD + ANCHOR, 1)

if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('source', type=Path)
    args = cli.parse_args()
    print(instrument(args.source.read_text()), end='')
