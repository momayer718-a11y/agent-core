"""Recover job-level observations and costs from compact frozen schedules."""

import argparse
import csv
from pathlib import Path
import sys

from earlygaps import gaps

ROOT = Path(__file__).resolve().parent
BATCHES = ("dev", "hold", "short", "phase", "board", "test")
COLUMNS = ("pair arm rule side round arrive gap median2 early wait send done known total "
           "late notice keep_total keep_notice immediate_total").split()


def ledger(batch, method, ids, first=0, last=None, role="F", arms=(0, 1)):
    if batch not in BATCHES or role not in ("F", "P", "both"):
        raise ValueError("unknown selection")
    if first < 0 or (last is not None and last < first):
        raise ValueError("invalid range")

    def read(name):
        with (ROOT / f"{batch}_{name}.csv").open(encoding="utf-8", newline="") as fp:
            yield from csv.DictReader(fp)

    sites = {(int(r["id"]), int(r["arm"])): r for r in read("cases")}
    chosen = [(i, arm) for i in ids for arm in arms]
    if not chosen or any(pair not in sites for pair in chosen):
        raise ValueError("unknown pair")
    clocks = [x["arrivalA_arrivalB"] for x in read("arrivals")]
    tapes = [x["wait_queue_lag_AB"] for x in read("traces")]
    subset = set(chosen)
    selected = {}
    for r in read("runs"):
        pair = int(r["id"]), int(r["arm"])
        label = r["rule"]
        if pair in subset and label in (method, "keep", "immediate"):
            selected[pair, label] = tapes[int(r["trace"])].split("/")
    for pair in chosen:
        if (pair, method) not in selected:
            raise ValueError("unknown rule")
        site = sites[pair]
        dates = clocks[int(site["calendar"])].split("/")
        work = selected[pair, method]
        base = selected[pair, "keep"]
        now = selected[pair, "immediate"]
        for s in (0, 1):
            who = "P" if int(site["first"]) == s else "F"
            if role != "both" and role != who:
                continue
            times = [int(t.split(".")[s]) for t in dates]
            stats = gaps(times, 5)
            for j, (arrival, info, step, ref, inst) in enumerate(
                    zip(times, stats, work, base, now, strict=True)):
                if j < first or (last is not None and j > last):
                    continue
                k = 3 * s
                wait, queue, notice = map(int, step[k:k + 3])
                sub = arrival + wait
                done = sub + queue + 1
                yield (*pair, method, "AB"[s], j, arrival, info["gap"], info["median2"],
                       info["early"], wait, sub, done, done + notice, done - arrival,
                       int(done - arrival > 2), notice, 1 + int(ref[k]) + int(ref[k + 1]),
                       int(ref[k + 2]), 1 + int(inst[k]) + int(inst[k + 1]))


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("batch", choices=BATCHES)
    cli.add_argument("rule")
    cli.add_argument("ids", nargs="+", type=int)
    cli.add_argument("--role", choices=("F", "P", "both"), default="F")
    cli.add_argument("--arm", type=int, choices=(0, 1))
    cli.add_argument("--first", type=int, default=0)
    cli.add_argument("--last", type=int)
    args = cli.parse_args()
    arms = (0, 1) if args.arm is None else (args.arm,)
    try:
        data = list(ledger(args.batch, args.rule, args.ids, args.first, args.last, args.role, arms))
        if not data:
            raise ValueError("no selected job")
    except ValueError as exc:
        cli.error(str(exc))
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(COLUMNS)
    writer.writerows(data)


if __name__ == "__main__":
    main()
