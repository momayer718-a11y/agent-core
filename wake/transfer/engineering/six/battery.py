"""Frozen generators and independent checks. All data are generated in memory."""

from hashlib import sha256
from pathlib import Path
import sys

from audit_free import independent_free
from audit_tail import independent
from certificates import independent_signs
from horizons import review
from initial import save, stage_one
from natural import supplement
from second import stage_two


def verify_freeze():
    for line in Path("FROZEN.txt").read_text(encoding="ascii").splitlines():
        digest, name = line.split("  ")
        if sha256(Path(name).read_bytes()).hexdigest() != digest:
            raise ValueError("frozen material changed: "+name)


def build(length):
    data = stage_one(length)
    data.update(stage_two(data))
    data.update(supplement(data))
    data.update(review(data))
    return data


def check(data, length):
    count = independent(data, length)
    audit = independent_free(data, length)
    secondary = independent_signs(data, length)
    print("Schedule length", length, "matched", count, "natural", audit,
          "long horizon", secondary, flush=True)


if __name__ == "__main__":
    # This is a write-once entry for data production, separate from verify.py.
    if sys.argv[1:] != ["produce"]:
        raise SystemExit("use verify.py for read-only checks")
    verify_freeze()
    if list(Path(".").glob("hold_*")):
        raise SystemExit("no overwrite")
    batch = build(3)
    check(batch, 3)
    save(batch, "hold")
