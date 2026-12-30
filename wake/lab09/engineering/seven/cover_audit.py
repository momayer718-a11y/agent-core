"""Independent replay of the training and challenge schedules."""

import csv
from collections import Counter
from functools import lru_cache
from io import StringIO
from itertools import product
import json
from pathlib import Path
import sys

from review import (Audit, BASE, CABLES, RAW, STRATEGIES, fast, keys,
                    line, needs, observations, require, response, table, verify_spend)


def ring(degree, order):
    """Generate by extending necklaces in place, rather than sorting words."""
    indices = [0]*(degree+1)
    digits = []

    def extend(j, period):
        if j > degree:
            if degree % period == 0:
                digits.extend(indices[1:period+1])
            return
        indices[j] = indices[j-period]
        extend(j+1, period)
        for v in range(indices[j-period]+1, 4):
            indices[j] = v
            extend(j+1, j)
    extend(1, 1)
    if order == "back":
        digits.reverse()
    alpha = dict(up="5678", down="8765", back="5786")[order]
    return "".join(alpha[digits[j % len(digits)]] for j in range(66))


def scope(arm):
    return (["up"], [1, 2, 3, 8, 31]) if arm == "dev" else (
        ["down", "back"], [5, 13, 34, 89])


def arrangement(wire, axis, mark, probe, phase, k):
    a, b, d, e = wire if axis == 0 else wire[2:] + wire[:2]
    other = (d+e) * (k+1)
    x = (a+b)[probe]
    return a + (a+b)[mark] + other[phase:phase+k] + x + a + x + b + x, (d+e)[probe]


@lru_cache(8192)
def decide_before(past, known, x):
    return response(past, known, x)[:2]


def check_path(row, past, known):
    tests = tuple(row[k] for k in STRATEGIES[1:-1])
    for j, x in enumerate(row["gaps"]):
        predictions, state = decide_before(past, known, x)
        require(predictions[1:] == tuple(s[j] for s in tests) and state == row["state"][j],
                ("choices", row.get("id", row["source"]), j))
        past += x
        known += row["needs"][j]
    return ("0"*len(row["gaps"]), *tests, row["needs"])


def check_models(wire, row):
    word, out = BASE, "0"*len(BASE)
    for i, (x, v) in enumerate(zip(row["gaps"], row["needs"])):
        word += x
        out += v
        exact = True
        assembled = []
        for g in RAW:
            real = "".join(sorted(wire[:2] if g in wire[:2] else wire[2:]))
            seen = observations(word, out, g)
            retained = table(frozenset(seen), keys(word), frozenset(word))[3]
            chosen = sorted((s for s, _ in retained), key=lambda s: (len(s), s))
            assembled.append(".".join(s or "-" for s in chosen))
            if chosen != [real]:
                exact = False
            else:
                # Check actual occurrences of both representative keys.
                used = {max(real, key=lambda a: word.rfind(a, 0, j))
                        for j, y in enumerate(word)
                        if y == g and any(a in word[:j] for a in real)}
                exact &= set(real) == used
        require(str(int(exact)) == row["exact"][i], ("timing", row["source"], i))
    require("/".join(assembled) == row["survivors"], "remaining masks")


def edit_check(train, r, other):
    past = BASE + train["gaps"] + r["gaps"][:-5]
    known = "0"*len(BASE) + train["needs"] + r["needs"][:-5]
    i = len(BASE) + len(train["gaps"])
    x = r["gaps"][-5]
    for op in ("drop", "swap", "book"):
        current = other if op == "book" else x
        evidence = observations(past, known, current)
        new = list(past)
        if op == "drop":
            new.pop(i+1)
        elif op == "swap":
            new[i:i+2] = reversed(new[i:i+2])
        answer = table(frozenset(evidence), keys("".join(new)), frozenset(new))[1]
        require(answer == r[op], ("edit", op, r["id"]))


def count(t, choices, need):
    for name, p in zip(STRATEGIES, choices, strict=True):
        event = Counter(zip(p, need))
        t[name].update(dict(items=len(need), worlds=1, need=need.count("1"),
                            wrong=event["1", "0"], miss=event["0", "1"],
                            perfect=need == p, no_need="1" not in need))


def ledger():
    return {name: Counter() for name in STRATEGIES}


def audit(data, arm):
    def read(name):
        return list(csv.DictReader(StringIO(data[f"{name}_{arm}.csv"])))
    patterns, lengths = scope(arm)
    training = read("learn")
    exams = read("reach")
    raw_train = {t["source"]: t for t in training}
    raw_test = {t["id"]: t for t in exams}
    nt = 3 * len(patterns) * len(CABLES)
    nx = nt * 16 * len(lengths)
    require(len(raw_train) == len(training) == nt, "training size")
    require(len(raw_test) == len(exams) == nx, "test size")
    report = json.loads(data[f"coverage_{arm}.json"])
    warm = line(BASE, "00000", "10000")[1] - 25
    app = 0
    for rank in range(1, 4):
        ready = []
        table_out = report[str(rank)]
        train, whole = Audit(), Audit()
        costs, fit, transfer, total, probes = (ledger() for _ in range(5))
        effects = {op: Counter() for op in ("drop", "swap", "book")}
        changes, seen = Counter(), Counter()
        per_k = {str(k): Counter() for k in lengths}
        for style, wire in product(patterns, CABLES):
            label = f"{style}-{rank}-{wire}"
            prev = raw_train[label]
            history = ring(rank, style)
            require(prev["gaps"] == history and prev["needs"] == needs(wire, history),
                    "training contents")
            check_models(wire, prev)
            initial = check_path(prev, BASE, "00000")
            tr = tuple(map(int, history))
            train.one(tr, prev["needs"], initial, warm)
            count(fit, initial, prev["needs"])
            ends = [fast(tr, prev["needs"], q, warm)[1] - sum(tr) for q in initial]
            delay = prev["exact"].find("1")
            ready.append(dict(source=label, first=delay+1 if delay >= 0 else None,
                              at_end=int(prev["exact"][-1])))
            for axis, target, phase, k in product((0, 1), (0, 1), (0, 1), lengths):
                twins = []
                length = per_k[str(k)]
                for mark in (0, 1):
                    key = f"{label}-{axis}{mark}{target}{phase}-{k}"
                    r = raw_test[key]
                    word, alt = arrangement(wire, axis, mark, target, phase, k)
                    require((r["source"], r["gaps"], r["needs"]) ==
                            (label, word, needs(wire, history+word)[66:]), key)
                    steps = tuple(map(int, word))
                    choices = check_path(r, BASE+history, "00000"+prev["needs"])
                    edit_check(prev, r, alt)
                    both = [a+b for a, b in zip(initial, choices)]
                    need = r["needs"]
                    require(need[-5::2] == str(mark)+"01", "opposite target")
                    count(transfer, choices, need)
                    count(total, both, prev["needs"]+need)
                    whole.one(tr+steps, prev["needs"]+need, both, warm)
                    seen["challenge"] += 1
                    seen["unseen_mark_through_x"] += history.find(word[1:3+k]) < 0
                    seen["new_probe_triple"] += history.find(word[k:k+3]) < 0
                    item = choices[-2]
                    length.update(dict(n=1, first_wrong=item[-5] != need[-5],
                                       any_wrong=item != need, mark_high=mark,
                                       miss_101=bool(mark and item[-5::2] != "101")))
                    for name, action, end in zip(STRATEGIES, choices, ends):
                        for tag, i in zip(("first", "return", "again"), (2+k, 4+k, 6+k)):
                            probes[name][tag+"_wrong"] += action[i] > need[i]
                            probes[name][tag+"_miss"] += action[i] < need[i]
                        probes[name]["hit_101"] += mark and action[-5::2] == "101"
                        probes[name]["all_three"] += action[-5::2] == need[-5::2]
                        charges = fast(steps, need, action, end)[0]
                        if name == "keep":
                            control = charges
                        if name == "consensus":
                            observed = charges
                        costs[name].update(zip(control, charges))
                    for op in effects:
                        flipped = item[:-5] + r[op] + item[-4:]
                        result = fast(steps, need, flipped, ends[-2])[0]
                        effects[op].update(zip(observed, result))
                        tag = ("same" if flipped == item else
                               "better" if flipped[-5] == need[-5] else "worse")
                        changes[op+"_"+tag] += 1
                    twins.append(r)
                low, high = twins
                equal = all(low[key][2:-5] == high[key][2:-5]
                            for key in ("gaps", "consensus", "needs"))
                seen["pairs"] += 1
                seen["equal_suffix"] += equal
                length.update(dict(pairs=1, equal_suffix=equal,
                                   both_first_correct=low["consensus"][-5] < high["consensus"][-5],
                                   triple_same=low["triple"][-5] == high["triple"][-5]))
        train.compare(table_out["training_fees"])
        whole.compare(table_out["entire_fees"])
        app += sum(whole.diff.values())
        for key, value in (("training", fit), ("entire", total), ("challenge", transfer),
                           ("probes", probes), ("learned", ready), ("lengths", per_k),
                           ("seen", seen), ("edits", changes)):
            require(table_out[key] == value, ("count", key, rank))
        for name in STRATEGIES:
            verify_spend(costs[name], table_out["challenge_fees"][name])
        for op in effects:
            verify_spend(effects[op], table_out["edited_minus_actual"][op])
    return dict(train=nt, trials=nx, arm=arm, single_full_course=app)


def files(arm):
    return {p: Path(p).read_text(encoding="utf-8") for p in
            (f"learn_{arm}.csv", f"reach_{arm}.csv", f"coverage_{arm}.json")}


if __name__ == "__main__":
    print(audit(files(sys.argv[1]), sys.argv[1]))
