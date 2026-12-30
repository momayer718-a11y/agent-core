"""Read-only check for a changed association. No automated remapping of advice."""

import argparse
import json
import sqlite3
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from corework.contract import parse, require
from corework.guard import advice, profile
from corework.learner import fit
from corework.watchbook import inspect_book, open_book, record


def changes(groups, previous, current):
    """Which groups moved? No outcomes, labels or current request needed."""
    return sorted(
        q for q, keys in groups.items() if any(previous[k] != current[k] for k in keys)
    )


def _eligible(frame, names):
    before = frame["before"]
    rows = frame["latest"]
    if before == 0 or rows.keys() != names:
        return None
    if any(
        row["tick"] != before - 1 or row["seen"] != before - 1 for row in rows.values()
    ):
        return None
    return {k: v["value"] for k, v in rows.items()}


def report(book, reference, checkpoint):
    """Verify the book before reducing its history to consecutive observations."""
    require(checkpoint is not None, "a saved checkpoint is required")
    checked = inspect_book(book, check=checkpoint)
    source = profile(reference)
    require(
        source["reference"] == checked["reference"], "wrong reference for this book"
    )
    groups = source["groups"]
    require(
        source["method"] == "observed" and all(groups.values()),
        "use fully assigned automatic groups",
    )
    channels = set(source["channels"])
    old, previous, action = None, None, None
    totals = {"same": 0, "other": 0, "still": 0, "several": 0, "missing": 0}
    observed = []
    # A feedback receipt can never serve as an extra transition.
    for receipt in checked["receipts"]:
        if receipt["op"] == "advise":
            action = receipt["event"]["query"]
        if receipt["op"] != "prepare":
            continue
        frame = receipt["frame"]
        now = frame["before"]
        panel = _eligible(frame, channels)
        if previous is not None:
            if (
                now != previous + 1
                or action not in groups
                or old is None
                or panel is None
            ):
                totals["missing"] += 1
            else:
                moved = changes(groups, old, panel)
                if len(moved) == 1:
                    if moved[0] == action:
                        totals["same"] += 1
                    else:
                        totals["other"] += 1
                        observed.append(
                            {
                                "after_query": action,
                                "before": now,
                                "moved_group": moved[0],
                                "changed": [
                                    k for k in groups[moved[0]] if old[k] != panel[k]
                                ],
                            }
                        )
                else:
                    totals["several" if moved else "still"] += 1
        old, previous, action = panel, now, None
    return advice(
        checkpoint=checked["checkpoint"],
        scope="completed transitions only",
        counts=totals,
        review=observed,
        note="只列相邻两拍间的读数变化。缺读数、无移动或多组同动均不能核实归属。未改变建议或权限。",
    )


def example(root):
    ids = ("west", "east")
    keys = ("a", "b")
    table = fit(
        [{"run": r, "steps": [[q, "ready"] for q in ids]} for r in ("first", "second")],
        depth=0,
    )
    frames = [{"tick": 0, "query": None, "values": {"a": 0, "b": 0}}]
    for i, q in enumerate(ids * 2):
        vals = frames[-1]["values"].copy()
        vals[keys[i % 2]] += 1
        frames.append({"tick": i + 1, "query": q, "values": vals})
    ref = {"samples": frames}
    book = root / "book"
    checkpoint = open_book(book, table, ref)["checkpoint"]
    for t, values in enumerate([(0, 0), (1, 0), (1, 1), (2, 1)]):
        before = [
            {"source": k, "value": v, "tick": t, "seen": t}
            for k, v in zip(keys, values, strict=True)
        ]
        checkpoint = record(
            book, checkpoint, {"op": "prepare", "tick": t + 1, "records": before}
        )["checkpoint"]
        if t < 3:
            checkpoint = record(
                book,
                checkpoint,
                {"op": "advise", "id": f"r{t}", "query": ("west", "west", "east")[t]},
            )["checkpoint"]
    return book, ref, checkpoint


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--demo", action="store_true")
    parser.add_argument("--check")
    parser.add_argument("reference", nargs="?")
    parser.add_argument("book", nargs="?")
    args = parser.parse_args()
    try:
        if args.demo:
            if args.reference or args.book or args.check is not None:
                parser.error("use --demo alone")
            with TemporaryDirectory() as tmp:
                data = report(*example(Path(tmp)))
        else:
            if not (args.reference and args.book and args.check):
                parser.error("supply reference, book, and --check")
            with Path(args.reference).open("rb") as stream:
                raw = stream.read(8 * 1024**2 + 1)
            require(len(raw) <= 8 * 1024**2, "reference too large")
            data = report(args.book, parse(raw), args.check)
    except (OSError, ValueError, sqlite3.Error, OverflowError, RecursionError):
        print("不能核实记录、参考样本或检查点。没有产生任何建议。", file=sys.stderr)
        return 2
    print(json.dumps(data, ensure_ascii=False, sort_keys=True, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
