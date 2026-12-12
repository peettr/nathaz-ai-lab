"""Select the actual uncollated OpenFOAM checkpoint by saved step index."""
from decimal import Decimal
from pathlib import Path
import re
import sys

TIME = re.compile(r"(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?\Z")
INDEX = re.compile(r"(?m)^\s*index\s+(\d+)\s*;")
FIELDS = ("delta", "IDDESDeltaPaper.fd")


def choose(case, ranks, expected_index):
    names = []
    for rank in range(ranks):
        proc = case / f"processor{rank}"
        candidates = []
        for time in proc.iterdir():
            meta = time / "uniform" / "time"
            if not TIME.fullmatch(time.name) or not meta.is_file():
                continue
            indexes = INDEX.findall(meta.read_text(encoding="ascii"))
            if len(indexes) != 1:
                raise ValueError(f"expected one saved index: {meta}")
            if int(indexes[0]) == expected_index:
                candidates.append(time)
        if len(candidates) != 1:
            raise ValueError(f"{proc}: expected one checkpoint for index {expected_index}, got {candidates}")
        time = candidates[0]
        for name in FIELDS:
            field = time / name
            if not field.is_file() or not field.stat().st_size:
                raise ValueError(f"missing/empty field: {field}")
        names.append(time.name)
    if len(set(names)) != 1:
        raise ValueError(f"ranks disagree on exact checkpoint name: {names}")
    if Decimal(names[0]) <= 0:
        raise ValueError(f"invalid final time: {names[0]}")
    return names[0]


if __name__ == "__main__":
    case, ranks, step = sys.argv[1:]
    if int(ranks) < 1 or int(step) < 1:
        raise SystemExit("invalid rank count or step index")
    print(choose(Path(case), int(ranks), int(step)))
