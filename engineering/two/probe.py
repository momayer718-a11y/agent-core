"""Combined faults against the installed contract. See MATRIX.md for the oracle."""

import argparse
from collections import Counter
from itertools import product
import json
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory

from pilot import HERE, TOTALS, commit, feed, path, require, Workspace
from corework.demo import segmented

RIGHTS = ("same", "off", "renewed")
CHANGES = ("same", "input", "invalidation", "artifact")
TIMES = ("missing", "returned", "reviewed")


def setup(root, inbox):
    ws = Workspace(root)
    plan = segmented()
    plan.update(id="acceptance2", worker="author")
    for spec in plan["items"]:
        spec["sources"] = list(TOTALS)
    ws.init(plan)
    (root / "source.txt").write_bytes(b"one")
    inbox.mkdir()
    for spec in plan["items"]:
        name = spec["id"]
        (root / spec["artifact"]).write_bytes(name.encode())
        (inbox / (name + ".bin")).write_bytes(name.encode())
        ack = commit(root, "submit", name, ticket=ws.status()["tickets"][name])
        packets = feed(inbox, ack, spec["target"])
        for p in packets:
            commit(root, "collect", name, packet=p)
        if name == "draft":
            original = packets[1:]
        commit(root, "review", name)
    require(ws.status()["summary"]["complete"], "initial condition")
    return original


def expected(mask, noted, extra, writer, receiver, change, stage):
    """No product internals. Conditions below are stated in the test registration."""
    if receiver == "off":
        current = "blocked"
    elif extra:
        current = "conflict"
    elif mask and stage == "missing":
        current = "unknown"
    elif stage != "reviewed" and (noted or receiver == "renewed"):
        current = "submitted"
    elif writer == "off":
        current = "blocked"
    elif change != "same" or writer == "renewed":
        current = "stale"
    else:
        current = "verified"
    downstream_valid = current == "verified" and receiver == "same"
    next_items = ["draft"] if current == "stale" else []
    if current == "verified" and not downstream_valid:
        next_items.append("report")
    held = ["draft"] if current in ("blocked", "unknown", "conflict") else []
    if current != "verified":
        held.append("report")
    usable = (
        (["draft"] if current == "verified" else [])
        + ["chart"]
        + (["report"] if downstream_valid else [])
    )
    return {
        "states": [current, "verified", "verified" if downstream_valid else "stale"],
        "roots": [
            ["draft"] if current != "verified" else [],
            [],
            []
            if downstream_valid
            else ["report"]
            if current == "verified"
            else ["draft"],
        ],
        "tickets": next_items,
        "summary": {
            "complete": downstream_valid,
            "reusable": usable,
            "next": next_items,
            "review": ["draft"] if current == "submitted" else [],
            "hold": held,
        },
        "receiver_visible": receiver != "off",
        "submitted": [1, 1, 1],
    }


def actual(root):
    ws = Workspace(root)
    view = ws.status()
    diagnosis = ws.recover()
    return {
        "states": [r["state"] for r in view["rows"]],
        "roots": [r["roots"] for r in diagnosis["rows"]],
        "tickets": list(view["tickets"]),
        "summary": view["summary"],
        "receiver_visible": "draft" in diagnosis["observations"],
        "submitted": list(view["revisions"].values()),
    }


def prepare(root, packets, mask, noted, extra, writer, receiver):
    absent = {}
    for i, p in enumerate(packets):
        if mask & (1 << i):
            file = path(root, "draft", p)
            absent[file.name] = file.read_bytes()
            file.unlink()
    if noted:
        require(
            commit(root, "review", "draft")["state"] == "unknown", "unrecorded loss"
        )
    if extra:
        p = packets[0]
        other = {**p, "record": {**p["record"], "effect": "other"}}
        commit(root, "collect", "draft", packet=other)
    for setting, permission in [(writer, "submit"), (receiver, "review")]:
        if setting != "same":
            commit(root, "revoke", "draft", permission=permission)
        if setting == "renewed":
            commit(root, "grant", "draft", permission=permission)
    return absent


def run(base):
    original = base / "original"
    packets = setup(original, base / "receiver")
    faults = []
    summary = {stage: Counter() for stage in TIMES}
    cases = 0
    losses = [(0, False)] + list(product(range(1, 8), (False, True)))
    for (mask, noted), extra, worker, receiver in product(
        losses, (False, True), RIGHTS, RIGHTS
    ):
        with TemporaryDirectory(dir=base) as tmp:
            folder = Path(tmp)
            seed = shutil.copytree(original, folder / "conditions")
            params = (mask, noted, extra, worker, receiver)
            absent = prepare(seed, packets, *params)
            for change in CHANGES:
                root = shutil.copytree(seed, folder / change)
                if change == "input":
                    (root / "source.txt").write_bytes(b"two")
                if change == "artifact":
                    (root / "draft.txt").write_bytes(b"changed")
                if change == "invalidation":
                    commit(root, "invalidate", "draft")
                cases += 1
                for stage in TIMES:
                    if stage == "returned":
                        for name, payload in absent.items():
                            (root / "receipts" / "draft" / "1" / name).write_bytes(
                                payload
                            )
                    if (
                        stage == "reviewed"
                        and receiver != "off"
                        and not extra
                        and (noted or receiver == "renewed")
                    ):
                        commit(root, "review", "draft")
                    want = expected(*params, change, stage)
                    got = actual(root)
                    if got != want:
                        faults.append(
                            {
                                "case": [*params, change, stage],
                                "expected": want,
                                "actual": got,
                            }
                        )
                    summary[stage][got["states"][0]] += 1
                require(
                    sum(
                        row["action"] == "submit"
                        for row in Workspace(root).replay()["events"]
                    )
                    == 3,
                    "new submission",
                )
    require(
        cases == 1080 and all(sum(t.values()) == cases for t in summary.values()),
        "incomplete matrix",
    )
    return {
        "cases": cases,
        "views": cases * len(TIMES),
        "draft_states": summary,
        "mismatches": faults,
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--check", action="store_true")
    args = p.parse_args()
    with TemporaryDirectory() as tmp:
        result = run(Path(tmp))
    text = json.dumps(result, indent=2, sort_keys=True) + "\n"
    if args.check:
        require(
            (HERE / "matrix.json").read_text(encoding="utf-8") == text, "matrix drift"
        )
        print("1,080 fault combinations and 3,240 checks reproduced")
    else:
        print(text, end="")
    require(not result["mismatches"], "contract violations")
