"""Inspect complete jobs in a recorded schedule without recomputing the policy."""

import argparse
import csv
from pathlib import Path
import sys


ROOT = Path(__file__).resolve().parent
BATCHES = ("pilot", "turn", "ride", "cross", "loop", "repeat")
COLUMNS = ("id rule worker job round meters launch ready wait send queue done elapsed "
           "ready_cost pickup exit keep_done keep_exit reference_wait").split()


def records(tag, ids, names, start=0, end=None, parties=("F",)):
    if tag not in BATCHES or start < 0 or (end is not None and end < start):
        raise ValueError("selection")
    if not ids or not names or not parties or set(parties) - {"P", "F"}:
        raise ValueError("empty or invalid selection")

    def rows(kind):
        with (ROOT / f"{tag}_{kind}.csv").open(encoding="utf-8", newline="") as stream:
            yield from csv.DictReader(stream)

    cases = {int(r["id"]): r for r in rows("cases")}
    if not set(ids) <= set(cases):
        raise ValueError("unknown schedule")
    dates = [r["starts_ready_meters"].split("/") for r in rows("journeys")]
    tapes = [r["wait_press_collection"].split("/") for r in rows("traces")]
    runs = {(int(r["id"]), r["rule"]): tapes[int(r["tape"])] for r in rows("runs")}
    if any((i, name) not in runs for i in ids for name in names):
        raise ValueError("unknown method")
    for i in ids:
        a = cases[i]
        for name in names:
            for j, (line, actual, baseline, ref) in enumerate(zip(
                    dates[int(a["plan"])], runs[i, name], runs[i, "keep"], runs[i, "oracle"],
                    strict=True)):
                if j < start or (end is not None and j > end):
                    continue
                t = list(map(int, line.split(".")))
                for role in parties:
                    s = int(role == "F")
                    owner = "AB"[s ^ int(a["first"])]
                    launch, ready = t[s], t[2 + s]
                    wait = s * int(actual[0])
                    send = ready + wait
                    queue, pickup = int(actual[1 + s]), int(actual[3 + s])
                    done = send + queue + 2
                    keep = ready + s * int(baseline[0]) + int(baseline[1 + s]) + 2
                    yield (i, name, owner, role, j, ".".join(map(str, t[4:])), launch, ready,
                           wait, send, queue, done, done - send, done - ready, pickup,
                           done + pickup + 3, keep, keep + int(baseline[3 + s]) + 3,
                           s * int(ref[0]))


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("batch", choices=BATCHES)
    cli.add_argument("ids", nargs="+", type=int)
    cli.add_argument("--rules", nargs="+", required=True)
    cli.add_argument("--first", type=int, default=0)
    cli.add_argument("--last", type=int)
    cli.add_argument("--both", action="store_true")
    opt = cli.parse_args()
    try:
        stream = records(opt.batch, opt.ids, opt.rules, opt.first, opt.last,
                         ("P", "F") if opt.both else ("F",))
        first = next(stream, None)
        if first is None:
            raise ValueError("no selected work")
        out = csv.writer(sys.stdout, lineterminator="\n")
        out.writerow(COLUMNS)
        out.writerow(first)
        out.writerows(stream)
    except ValueError as exc:
        cli.error(str(exc))


if __name__ == "__main__":
    main()
