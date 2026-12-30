"""Frozen four-contact trials and an external check on what could be inferred."""

from collections import Counter
import csv
import io
from itertools import combinations

from guard import Guard
from plant import wirings
from record import evaluate, pretty


def beyond():
    result = set()
    for cols in combinations(range(4), 3):
        a, b, c = [sum(1 << x for x in range(16) if (x >> i) & 1) for i in cols]
        result.update((a & b & c, a | b | c, a ^ b ^ c, (a & b) | (a & c) | (b & c),
                       (a | b) & ~c, (b | c) & ~a, (c | a) & ~b))
    return sorted(result)


def outside_view(log, policy, tables):
    # Each bit indexes one permitted wiring, not a vote from the worker.
    all_worlds = (1 << len(tables))-1
    yes = [sum(1 << i for i, w in enumerate(tables) if w & (1 << x)) for x in range(16)]
    tally = Counter()
    for row in csv.DictReader(io.StringIO(log)):
        xs = [int(x, 16) for x in row["inputs"]]
        moves = int(row[policy], 16)
        actual = int(row["stopped"], 16)
        marks = row[policy+"_view"]
        candidates = all_worlds
        previous = []
        first = set()
        mistaken = False
        for j, x in enumerate(xs):
            halted = bool(actual & (1 << j))
            use = bool(moves & (1 << j))
            supports, rejects = candidates & yes[x], candidates & ~yes[x]
            status = ("conflict" if not candidates else "open" if supports and rejects
                      else "can" if supports else "stay")
            tally[status] += 1
            tally["early_use"] += int(use and status != "can")
            tally["passed"] += int(not use and status == "can")
            tally["second_skip"] += int(j >= 18 and not use and halted)
            tally["second_error"] += int(j >= 18 and use and not halted)
            if use and not halted:
                mistaken = True
                tally["wrong_"+status] += 1

            if use and halted and x not in first and status == "can":
                tally["novel_certified_correct"] += 1
                tally["several"] += int(candidates.bit_count() > 1)
                needed = []
                for k, (_, note) in enumerate(previous):
                    alternatives = all_worlds & ~yes[x]
                    for t, (constraint, _) in enumerate(previous):
                        if k != t:
                            alternatives &= constraint
                    if alternatives:
                        needed.append(note)
                tally["depends"] += int(bool(needed))
                tally["disagreement"] += int("D" in needed)
                if ("D" in needed and j < 18 and ((moves >> (j+16)) & 1)
                        and not (moves & (5 << (j-1))) and not (actual & (5 << (j-1)))):
                    tally["one_and_again"] += 1

            if not use:
                # Only the ordinary belt bill reveals this constraint.
                constraint = yes[x] if row[policy+"_receipts"][j] == "6" else all_worlds & ~yes[x]
                candidates &= constraint
                previous.append((constraint, marks[j]))
            first.add(x)
        tally["inconsistent"] += int(not candidates)
        tally["hidden"] += int(mistaken and bool(candidates))
        tally["exposed"] += int(mistaken and not candidates)
        tally["unique"] += int(candidates.bit_count() == 1)
        tally["several_left"] += int(candidates.bit_count() > 1)
    return tally


def held():
    logs, totals, evidence = {}, {}, {}
    small = wirings(4)
    for group, tables in (("held", small), ("outside", beyond())):
        log, counts = evaluate(4, tables, ("M", "B"), Guard)
        logs[group+".csv"] = log
        totals[group] = counts
        evidence[group] = {label: outside_view(log, label, small) for label in ("M", "B")}
    return {**logs, "totals.json": pretty(totals), "evidence.json": pretty(evidence)}


if __name__ == "__main__":
    print(held()["evidence.json"], end="")
