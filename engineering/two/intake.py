"""Reconstruct the one-off stale handoff and check the programmed recovery.

This file supplies the environment and a deterministic control only. The
independent receiver was given neither this file nor any expected outcomes.
"""

import argparse
import json
from pathlib import Path
import tempfile

from pilot import (
    ROOT,
    HERE,
    build,
    canonical,
    commit,
    path,
    require,
    sources,
    Workspace,
)


def prepare(base, repo):
    manifest = json.loads((HERE / "inventory.json").read_bytes())
    material = sources(repo, manifest)
    base.mkdir()
    root = base / "work"
    with tempfile.TemporaryDirectory() as tmp:
        packets = build(root, Path(tmp) / "received", material)
    ws = Workspace(root)
    previous = ws.status()
    require(previous["summary"]["complete"], "historical view")
    (base / "snapshot.json").write_bytes(canonical(previous))
    (base / "checkpoint.txt").write_text(
        previous["checkpoint"] + "\n", encoding="utf-8"
    )
    inbox = base / "inbox"
    inbox.mkdir()
    for key, row in [
        ("larch", packets["08"][1]),
        ("oak", packets["07"][2]),
        ("maple", packets["08"][3]),
        ("birch", packets["E3"][1]),
    ]:
        (inbox / (key + ".json")).write_bytes(canonical(row))
    path(root, "08", packets["08"][3]).unlink()
    commit(root, "review", "08")
    packet = packets["E2"][1]
    commit(
        root,
        "collect",
        "E2",
        packet={**packet, "record": {**packet["record"], "effect": "another"}},
    )
    commit(root, "review", "E2")
    commit(root, "revoke", "E1", permission="review")
    commit(root, "invalidate", "11")
    return ws.recover()


def observe(base):
    history = json.loads((base / "snapshot.json").read_bytes())
    ws = Workspace(base / "work", since=history["checkpoint"])
    state = ws.recover()
    return {
        "seq": state["seq"],
        "summary": state["summary"],
        "roots": state["rows"][-1]["roots"],
        "states": {r["id"]: r["state"] for r in state["rows"]},
        "missing": state["rows"][1]["missing"],
        "submissions": sum(e["action"] == "submit" for e in ws.replay()["events"]),
    }


def control(base, repo):
    prepare(base, repo)
    before = observe(base)
    receipt = json.loads((base / "inbox" / "maple.json").read_bytes())
    commit(base / "work", "collect", "08", packet=receipt)
    commit(base / "work", "review", "08")
    after = observe(base)
    require(
        before["missing"] == {"inspection": [[2, 2]]} and not after["missing"],
        "missing row",
    )
    require(
        before["submissions"] == after["submissions"] == 9
        and after["seq"] == before["seq"] + 2,
        "operation count",
    )
    require(
        after["roots"] == ["11", "E1", "E2"]
        and after["summary"]
        == {
            "next": ["11"],
            "hold": ["E1", "E2", "integration"],
            "reusable": ["07", "08", "09", "10", "E3"],
            "review": [],
            "complete": False,
        },
        "remaining scope",
    )
    return {"past_all_verified": True, "before": before, "programmed_control": after}


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--repo", type=Path, default=ROOT)
    p.add_argument("--check", action="store_true")
    args = p.parse_args()
    with tempfile.TemporaryDirectory() as d:
        text = json.dumps(control(Path(d) / "desk", args.repo), indent=2) + "\n"
    if args.check:
        require(
            (HERE / "intake.json").read_text(encoding="utf-8") == text, "handoff drift"
        )
        print("Stale handoff reproduced. Five reusable, one independent, three held.")
    else:
        print(text, end="")
