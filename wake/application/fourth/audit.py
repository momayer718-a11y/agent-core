"""Reconstruct an archive without importing the planner, simulator or scorer."""
from collections import Counter
from itertools import permutations
import json
from pathlib import Path
from bound import answer, certify, probes

HERE = Path(__file__).resolve().parent
STAGES = ("LMT", "MT", "T", "N")
CONTROL = {"baseline": ("tx", "key", "blind", "hold", "guess"),
           "edge": ("route", "cut", "drop", "late")}
MASKS = tuple(format(i, "03b") for i in range(8))
BOOKS = tuple("".join(p) for p in permutations("ABC"))


def need(test, label):
    if not test:
        raise ValueError(label)


def same(observed, expected, label):
    need(json.dumps(observed, sort_keys=True, allow_nan=False)
         == json.dumps(expected, sort_keys=True, allow_nan=False), label)


def archive():
    return {name: json.loads((HERE / (name.lower() + ".json")).read_bytes())
            for name in (*STAGES, *CONTROL)}


def trace(tree, stage, book, mask):
    reads = []
    while "read" in tree:
        key = tree["read"]
        if key not in probes(stage, mask):
            reads.append([key, None])
            return reads, "???"
        value = answer(book, mask, key)
        reads.append([key, value])
        tree = tree["next"][value]
    return reads, tree["act"]


def reconstruct(row, arm, plans=None):
    mask, book, budget = row["floor"], row["book"], row["budget"]
    reads = []
    if plans is not None:
        stage = "T" if arm in ("drop", "late") else arm
        tree = plans[mask][str(budget)]["tree"]
        reads, decision = trace(tree, stage, book, mask)
    elif arm == "hold":
        decision = "???"
    elif arm in ("route", "cut"):
        decision = ">>>"
    elif arm == "guess":
        decision = ("RRR" + "CCC")[mask.count("0"):mask.count("0")+3]
    else:
        need(arm in ("blind", "key", "tx"), "unknown method")
        decision = "RRR"
    if decision == ">>>":
        routed = "".join(n for n in book if mask[book.index(n)] == "1")
        requests = routed if arm == "route" else "".join("BCA"["ABC".index(n)] for n in routed)
    else:
        requests = "".join("ABC"[i] for i in range(3) if decision[i] == "R")
    same([row["reads"], row["decision"], row["requests"]],
         [reads, decision, requests], "observation or action")
    original = [book[i] for i, bit in enumerate(mask) if bit == "0"]
    timeline = [["initial", n] for n in original]
    if arm == "late" and requests:
        timeline.append(["late", requests[0]])
    already = {n for origin, n in timeline}
    for idx, name in enumerate(requests):
        if (arm == "drop" and idx == 0) or (arm in {"tx", "key"} and name in already):
            continue
        timeline.append(["retry", name])
    same(row["receipts"], timeline, "receiver history")
    frequencies = [sum(entry[1] == n for entry in timeline) for n in "ABC"]
    missing = frequencies.count(0)
    extra = len(timeline) - (3 - missing)
    wrong = sum(decision[i] != "?" and frequencies[i] != 1 for i in range(3))
    pending = decision.count("?")
    fee = sum({"L": 1, "M": 2, "T": 3}[k[0]] for k, v in reads if v is not None)
    total = fee + 2 * len(requests)
    need(total <= budget, "budget")
    counts = dict(batches=1, actual_ok=int(frequencies == [1, 1, 1]),
                  resolved=int(not pending and not wrong),
                  requests=len(requests), repeated=len(set(requests) & already),
                  extra=extra, missing=missing, wrong=wrong, unknown=pending,
                  unresolved_batches=int(pending > 0), duplicate_batches=int(extra > 0),
                  short_batches=int(missing > 0), reads=len(reads), observation_cost=fee,
                  send_cost=total-fee, cost=total)
    same(row["metrics"], counts, "outcome accounting")
    return counts


def verify_rows(rows, arm, plans=None, budgets=(10,)):
    left = {(p, f, b) for p in BOOKS for f in MASKS for b in budgets}
    totals = {str(b): Counter() for b in budgets}
    for row in rows:
        key = row["book"], row["floor"], row["budget"]
        need(key in left, "unexpected or repeated history")
        left.remove(key)
        totals[str(key[2])].update(reconstruct(row, arm, plans))
    need(not left, "missing history")
    return totals


def audit(records):
    results = {}
    previous = None
    for stage in STAGES:
        doc = records[stage]
        need(doc["stage"] == stage and set(doc["plans"]) == set(MASKS), "stage")
        plans = doc["plans"]
        for mask in MASKS:
            certify(stage, mask, plans[mask])
        if previous is None:
            need(doc["frozen"] == [], "unexpected predecessor")
            frozen = None
        else:
            frozen = verify_rows(doc["frozen"], stage, previous)["10"]
        costs = verify_rows(doc["paths"], stage, plans, range(11))
        coverage = [costs[str(i)]["resolved"] for i in range(11)]
        results[stage] = dict(main=costs["10"], frozen=frozen, by_budget=coverage,
                              first_full=coverage.index(48) if 48 in coverage else None)
        previous = plans
    for label, arms in CONTROL.items():
        results[label] = {}
        for arm in arms:
            tag = records["T"]["plans"] if arm in ("drop", "late") else None
            results[label][arm] = verify_rows(records[label][arm], arm, tag)["10"]
    return results


if __name__ == "__main__":
    report = audit(archive())
    for stage in STAGES:
        print(stage, report[stage]["by_budget"], "first full", report[stage]["first_full"])
    for group in CONTROL:
        print(group, {k: v["resolved"] for k, v in report[group].items()})
