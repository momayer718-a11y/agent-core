"""Frozen deterministic generators and independent reads for the two sets."""

from hashlib import sha256
from pathlib import Path
import sys

from analogue import z_study
from check_analogue import check_z
from clockwork import audit_first, check
from crosscheck import audit
from mechanism import examine
from receipts import compact, expand
from scope import inspect
from survey import initial, save


def verify_freeze():
    for row in Path("FROZEN.txt").read_text(encoding="ascii").splitlines():
        expected, name = row.split("  ")
        check(sha256(Path(name).read_bytes()).hexdigest() == expected, name)


def generate(length):
    print("First policy and controls", length, flush=True)
    raw = initial(length)
    print("Second policy, paired decisions and tail cycles", length, flush=True)
    raw.update(inspect(raw, length))
    print("Matched triples and mechanism audit", length, flush=True)
    raw.update(z_study(raw, length))
    raw.update(examine(raw, length))
    return raw


def independent(raw, length):
    print("Clock replay", audit_first(raw, length), flush=True)
    pairs = audit(raw, length)
    print("Independent single-side cycles", pairs, flush=True)
    controls = check_z(raw, length)
    print("Independent prior triples", controls, flush=True)
    check(pairs["common_jobs"] == 3*{3: 3000, 4: 11520}[length]*4*length,
          "ordinary opportunities")
    check(pairs["common_physics"]*length == pairs["common_jobs"], "shared physics")


def encode(raw):
    packed = compact(raw)
    check(expand(packed) == raw, "dictionary")
    return packed


if __name__ == "__main__":
    if sys.argv[1:] != ["produce"]:
        raise SystemExit("use verify.py for read-only checks")
    verify_freeze()
    if list(Path(".").glob("hold_*")):
        raise SystemExit("do not overwrite")
    result = generate(4)
    independent(result, 4)
    save(encode(result), "hold")
