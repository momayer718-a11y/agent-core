"""Print the physical job ledger of selected cases without running a policy."""

import argparse
import csv
from pathlib import Path
import sys

from localpast import prefixes
from views import read_trace


ROOT = Path(__file__).resolve().parent
BATCHES = ("dev", "hold", "short", "long", "cycle", "check")
HEADER = ("case method round job arrival submit start finish outside queue service total "
          "late immediate_total extra arrived returned").split()


def inspect(batch, method, cases, first, last, side):
    if batch not in BATCHES or first < 0 or (last is not None and last < first):
        raise ValueError("invalid sample or range")

    def read(name):
        with (ROOT / f"{batch}_{name}.csv").open("r", encoding="utf-8", newline="") as f:
            return list(csv.DictReader(f))

    sites = read("cases")
    if not cases or not all(0 <= i < len(sites) for i in cases):
        raise ValueError("invalid case")
    short = batch in ("short", "long")
    dates = None if short else read("arrivals")
    paths = read("traces")
    trials = {(int(r["id"]), r["policy"]): int(r["trace"]) for r in read("runs")}
    if any((i, method) not in trials for i in cases):
        raise ValueError("method not present")
    for i in cases:
        site = sites[i]
        clock = site["arrivals"] if short else dates[int(site["calendar"])]["arrivalA_arrivalB"]

        def trace(label):
            return read_trace(clock, paths[trials[i, label]]["outsideA_queueA_outsideB_queueB"])

        jobs, times = trace(method)
        _, immediate = trace("now")
        known = prefixes(jobs, times)
        for key in sorted(jobs, key=lambda j: (jobs[j][1], j)):
            owner, a, service, limit = jobs[key]
            position = int(key[1:])
            if side and side != owner:
                continue
            if position < first or (last is not None and position > last):
                continue
            sub, start, end = times[key]
            duration = end - a
            yield (i, method, position, key, a, sub, start, end, sub - a, start - sub,
                   service, duration, int(duration > limit), immediate[key][2] - a,
                   end - immediate[key][2], "/".join(known[key]["arrived"]),
                   "/".join(known[key]["returned"]))


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("batch", choices=BATCHES)
    cli.add_argument("method")
    cli.add_argument("ids", type=int, nargs="+")
    cli.add_argument("--first", type=int, default=0)
    cli.add_argument("--last", type=int)
    cli.add_argument("--side", choices=["A", "B"])
    args = cli.parse_args()
    result = csv.writer(sys.stdout, lineterminator="\n")
    try:
        found = list(inspect(args.batch, args.method, args.ids, args.first, args.last, args.side))
        if not found:
            raise ValueError("no job in that range")
        result.writerow(HEADER)
        result.writerows(found)
    except ValueError as exc:
        cli.error(str(exc))


if __name__ == "__main__":
    main()
