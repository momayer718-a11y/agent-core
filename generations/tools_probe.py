"""Run a fixed selection of reviewed programs on synthetic inputs outside the floor."""

import json
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from rehearsal.intake import STATIONS

from . import oracle, orders
from .lineage import identity, serialized, source
from .record import load
from .replay import document


def run(name, *, stdin=None, inputs=(), failure=None):
    program = source(name)
    with TemporaryDirectory() as d:
        folder = Path(d)
        (folder / "program.py").write_bytes(program)
        paths = []
        for i, item in enumerate(inputs):
            paths.append(f"view{i}.json")
            (folder / paths[-1]).write_bytes(serialized(item))
        result = subprocess.run(
            [sys.executable, "-I", "-B", "program.py", *paths],
            check=False,
            cwd=d,
            input=serialized(stdin) if stdin is not None else b"",
            capture_output=True,
            timeout=60,
        )
    if failure:
        if result.returncode == 0 or not result.stderr.decode().splitlines()[
            -1
        ].startswith(failure):
            raise AssertionError(f"expected {failure} from {name}")
        return failure
    result.check_returncode()
    return result.stdout.decode("utf8")


def split_views(n):
    r = load(f"stage{n}")
    doc = document(r)
    parts = [orders.seat(doc, s) for s in r["seats"].values()]
    for data in parts:
        if identity(serialized(data)) not in r["files"].values():
            raise AssertionError("generated view differs from workshop file")
    return parts


def solve(name, doc):
    lines = run(name, stdin=orders.seat(doc, STATIONS)).splitlines()
    if name == "m4_schedule.py":
        plan = json.JSONDecoder().raw_decode(lines[1].split(" ", 1)[1])[0]
    else:
        plan = json.loads(lines[-1])
    if int(lines[0].split()[0]) != oracle.evaluate(doc, plan):
        raise AssertionError(f"{name} score on its own input")
    return plan


def old_domain():
    original = load("stage2")
    if solve("m4_schedule.py", document(original)) != original["plan"]:
        raise AssertionError("first program in second issue")
    doc = document(load("stage3"))
    blocked = run(
        "m4_schedule.py", stdin=orders.seat(doc, STATIONS), failure="AssertionError"
    )
    hidden = {k: v for k, v in doc.items() if k != "links"}
    unlinked = solve("m4_schedule.py", hidden)
    linked = solve("p8_schedule.py", doc)
    if linked != load("stage3")["plan"]:
        raise AssertionError("replacement solver")
    return {
        "guard": blocked,
        "reported_without_links": oracle.evaluate(hidden, unlinked),
        "real_score_for_that_plan": oracle.evaluate(doc, unlinked),
        "new_tool": oracle.evaluate(doc, linked),
    }


def composing():
    parts = split_views(7)
    merged = run("l6_merge.py", inputs=parts)
    full = json.loads(merged)
    triple = load("stage7")
    plan = solve("p8_schedule.py", full)
    if (
        full != orders.seat(document(triple), STATIONS)
        or identity(merged.encode()) != triple["files"]["q5_combined.json"]
        or identity(serialized(plan)) != triple["files"]["issue9_solution.json"]
        or plan != triple["plan"]
    ):
        raise AssertionError("three-seat composition")
    week6 = run("issue6_merge.py", inputs=split_views(4))
    if json.loads(week6)["orders"] != document(load("stage4"))["orders"]:
        raise AssertionError("original two-seat merge")
    earlier = split_views(5)
    issue_limited = run("issue6_merge.py", inputs=earlier, failure="AssertionError")
    incomplete = run("l6_merge.py", inputs=parts[:-1], failure="AssertionError")
    # A contiguous sequence ending early and no links can pass without a manifest.
    for view in earlier:
        del view["links"]
        view["orders"].pop("W7-18", None)
    missing = json.loads(run("l6_merge.py", inputs=earlier))
    return {
        "three_seats": oracle.evaluate(full, plan),
        "fixed_issue_on_next": issue_limited,
        "omitted_seat": incomplete,
        "unlinked_truncation_accepted": len(missing["orders"]),
    }


def objectives():
    ordinary = load("stage10")
    covered = load("kept10")
    doc = document(ordinary)
    if doc != document(covered):
        raise AssertionError("not comparable")
    a = solve("p8_schedule.py", doc)
    b = solve("j2_schedule.py", doc)
    if a != ordinary["plan"] or b != covered["plan"]:
        raise AssertionError("wrong objective")
    # The earlier check indexes only the first file for site membership.
    split = split_views(9)
    failure = run("j2_check.py", inputs=split, failure="KeyError")
    merged = orders.seat(document(load("stage9")), STATIONS)
    checked = int(run("j2_check.py", inputs=[merged]).split()[0])
    if checked != load("stage9")["score"]:
        raise AssertionError("merged check")
    return {
        "ordinary": oracle.evaluate(doc, a),
        "covered": oracle.evaluate(doc, b),
        "verifier_on_split": failure,
        "verifier_after_merge": checked,
    }


def repair():
    record = load("changed6")
    doc = document(record)
    a, b = [orders.seat(doc, record["seats"][seat]) for seat in ("J9", "U4")]
    first = next(data for _, cmd, data, _ in record["actions"] if cmd == "post")
    points, left = orders.total(doc, first)
    status = {
        "issue": doc["issue"],
        "all_committed": first,
        "points": points,
        "remaining": left,
        "seats": [
            {"sites": v, "committed": k == "J9"} for k, v in record["seats"].items()
        ],
        "printed": ["ash", "elm"],
    }
    if identity(serialized(status)) != record["files"]["issue8_checkpoint_u4.json"]:
        raise AssertionError("print checkpoint mismatch")
    answers = run("best_after_post.py", inputs=[b], stdin=status).splitlines()
    rest = json.loads(answers[1])
    if (
        first | rest != record["plan"]
        or oracle.evaluate(doc, first | rest) != record["score"]
    ):
        raise AssertionError("recovery plan")
    joint = run("two_seat_compare.py", inputs=[a, b])
    if int(joint.split()[0]) != oracle.best(doc)[0]:
        raise AssertionError("replacement comparison")
    return {
        "already_committed": points,
        "extra": int(answers[0].split()[0]),
        "realized": record["score"],
        "if_both_free": int(joint.split()[0]),
    }


def report():
    return {
        "repair": repair(),
        "old": old_domain(),
        "composition": composing(),
        "objectives": objectives(),
    }


if __name__ == "__main__":
    print(json.dumps(report(), sort_keys=True, indent=2))
