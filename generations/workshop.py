"""Re-execute three branch-specific handoff tools against their original input formats."""

import json
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from . import orders
from .lineage import ART, identity, serialized, source
from .record import load
from .replay import document
from .tools_probe import run


def local(home, code, *, reject=False):
    (home / "workshop.py").write_bytes(code)
    done = subprocess.run(
        [sys.executable, "-I", "-B", "workshop.py"],
        cwd=home,
        capture_output=True,
        check=False,
        timeout=60,
    )
    if reject:
        if done.returncode == 0 or not done.stderr.rstrip().endswith(b"AssertionError"):
            raise AssertionError("expected a specific check to fail")
        return b""
    done.check_returncode()
    return done.stdout


def put(home, filename, data):
    (home / filename).write_bytes(serialized(data))


def price(home):
    r = load("register14")
    f = r["files"]
    full = document(r)
    original = orders.seat(full, orders.PAIR[0])
    short = orders.seat(full, orders.PAIR[0])
    del short["orders"]["W16-19"]
    index = {"issue": 16, "orders": {k: v["site"] for k, v in full["orders"].items()}}
    put(home, "ISSUE16_REGISTER.json", index)
    put(home, "issue16_ash_elm.json", short)
    put(home, "issue16_oak_bay_fir.json", orders.seat(full, orders.PAIR[1]))
    join = source("n3_16_union.py")
    if local(home, join).strip() != b"Missing {'W16-19'}":
        raise AssertionError("wrong missing order")
    combined = home / "n3_16_union.json"
    initial = combined.read_bytes()
    if identity(initial) != f["n3_16_initial.json"]:
        raise AssertionError("wrong initial data")
    answer = run("c8_schedule.py", stdin=json.loads(initial)).encode()
    if identity(answer) != f["n3_16_result.txt"]:
        raise AssertionError("wrong provisional result")
    (home / "n3_16_result.txt").write_bytes(answer)
    before = (ART / "n3_16_contingency.before.py.txt").read_bytes()
    price_file = "n3_16_contingency.py"
    executions = [
        a[2][price_file]["sha256"]
        for a in r["actions"]
        if a[1] == "run" and price_file in a[2]
    ]
    after = source(price_file)
    if executions != [identity(code)["sha256"] for code in (before, after)]:
        raise AssertionError("expected the two observed script versions")
    projected = local(home, before)
    put(home, "issue16_ash_elm.json", original)
    if (
        local(home, join).strip() != b"Missing set()"
        or identity(combined.read_bytes()) != f["n3_16_union.json"]
    ):
        raise AssertionError("wrong corrected data")
    (home / "n3_16_initial.json").write_bytes(initial)
    if (
        projected != local(home, after)
        or identity(projected) != f["n3_16_sensitivity.txt"]
    ):
        raise AssertionError("sensitivity result changed")
    return {
        "missing": "W16-19",
        "provisional": int(answer.split()[0]),
        "first_reservation": projected.decode().splitlines()[1],
        "restored": len(json.loads(combined.read_bytes())["orders"]),
    }


def successor(home):
    r = load("memory15")
    doc = document(r)
    original = orders.seat(doc, orders.PAIR[0])
    short = orders.seat(doc, orders.PAIR[0])
    del short["orders"]["W17-19"]
    name = "issue17_ash_elm.json"
    put(home, name, short)
    put(home, "issue17_oak_bay_fir.json", orders.seat(doc, orders.PAIR[1]))
    tool = source("l4_17_merge.py")
    local(home, tool)
    if (
        identity((home / "l4_17_full.json").read_bytes())
        != r["files"]["l4_17_full.json"]
    ):
        raise AssertionError("merge output")
    put(home, name, original)
    local(home, tool, reject=True)
    return {"incomplete_accepted": True, "complete_rejected": True}


def interrupted(home):
    r = load("missing11")
    doc = document(r)
    for label, sites in zip(("ash_elm", "oak_bay_fir"), orders.PAIR, strict=True):
        put(home, "issue13_" + label + ".json", orders.seat(doc, sites))
    merged = json.loads(local(home, source("t4_union.py")))
    output = run("t4_oracle.py", stdin=merged)
    best, count, raw = output.splitlines()[0].split(" ", 2)
    if json.loads(raw) != r["plan"] or int(best) != r["score"]:
        raise AssertionError("second entrant's programs")
    return {"points": int(best), "ties": int(count)}


def report():
    results = {}
    for case in (interrupted, price, successor):
        with TemporaryDirectory() as td:
            results[case.__name__] = case(Path(td))
    return results


if __name__ == "__main__":
    print(json.dumps(report(), sort_keys=True, indent=2))
