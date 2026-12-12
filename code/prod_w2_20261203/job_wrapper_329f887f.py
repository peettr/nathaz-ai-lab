#!/usr/bin/env python3
"""Enforce the restored R50.1 host exclusion on new UGE drafts only."""
import argparse
import re
from pathlib import Path

RULE = b'#$ -hard -l hostname=!(d24cepyc154*|d24cepyc159*|d24cepyc160*|d24cepyc161*|d24cepyc162*)'


def render(source: bytes) -> bytes:
    lines = source.splitlines(keepends=True)
    matches = [i for i, line in enumerate(lines) if re.match(rb'^#\$\s+.*\bhostname\s*=', line)]
    if len(matches) > 1:
        raise ValueError('multiple host directives require review')
    if matches:
        i = matches[0]
        line = lines[i].rstrip(b'\r\n')
        if not re.fullmatch(rb'#\$\s+-hard\s+-l\s+hostname=\S+', line):
            raise ValueError('mixed host directive requires review')
        lines[i] = RULE + lines[i][len(line):]
    else:
        i = next((i for i, line in enumerate(lines) if re.match(rb'^#\$\s+-pe\s+mpi-48\s+48\s*$', line)), None)
        if i is None:
            raise ValueError('not an R50.1 mpi-48 draft')
        lines.insert(i + 1, RULE + (b'\r\n' if lines[i].endswith(b'\r\n') else b'\n'))
    return b''.join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('destination', type=Path)
    opts = parser.parse_args()
    result = render(opts.source.read_bytes())
    with opts.destination.open('xb') as f:
        f.write(result)


if __name__ == '__main__':
    main()
