#!/usr/bin/env python3
"""R50.1 scheduler wrapper finalizer; run on new drafts before hashing/staging."""
import argparse
from pathlib import Path

# Liang Hu 12-09, #949e356e: remove only this inherited UGE host restriction.
OLD = b'#$ -hard -l hostname=!(d24cepyc154*|d24cepyc159*|d24cepyc160*|d24cepyc161*|d24cepyc162*)'


def render(source: bytes) -> bytes:
    lines = source.splitlines(keepends=True)
    matched = [line for line in lines if line.rstrip(b'\r\n') == OLD]
    if len(matched) > 1:
        raise ValueError('duplicate legacy hostname directive')
    return b''.join(line for line in lines if line.rstrip(b'\r\n') != OLD)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('source', type=Path)
    p.add_argument('new_job_sh', type=Path)
    a = p.parse_args()
    result = render(a.source.read_bytes())
    with a.new_job_sh.open('xb') as out:
        out.write(result)


if __name__ == '__main__':
    main()
