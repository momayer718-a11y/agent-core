"""Audit the short schedule table, accounting and observation classes."""

from collections import Counter, defaultdict
import csv
from io import StringIO
from itertools import product
import json
from pathlib import Path
import sys

from review import (Audit, BASE, CABLES, RAW, STRATEGIES, line, needs,
                    require, response)


def verify_opening(raw):
    opening = json.loads(raw)
    for arm, moves in (("learn", "10000"), ("always_left", "11111")):
        costs, end = line(BASE, "00000", moves)
        expect = [tuple(row[k] for k in ("local_A", "local_B", "A", "B", "C"))
                  for row in opening[arm]]
        require(costs == expect and end == 37, "opening")
    return end - sum(map(int, BASE))


def decode(row, n):
    def read(key):
        return format(int(row[key], 16), f"0{n}b")
    need = read("needs")
    strategies = ("0"*n, *(read(k) for k in STRATEGIES[1:-1]), need)
    return need, strategies


def check_choices(n, rows):
    totals = {p: Counter() for p in STRATEGIES}
    evidence = Counter()
    edits = {"drop": Counter(), "swap": Counter()}
    classes = [Counter() for _ in range(n)]
    by_word = {}
    for word, r in rows.items():
        need, strategies = decode(r, n)
        by_word[word] = (need, strategies)
        for p, choices in zip(STRATEGIES, strategies):
            events = Counter(zip(need, choices))
            t = totals[p]
            t["wrong"] += events["0", "1"]
            t["hit"] += events["1", "1"]
            t["miss"] += events["1", "0"]
            t["departures"] += choices.count("1")
            wrong = events["0", "1"] + events["1", "0"]
            t["clashes"] += wrong
            t["no_error_paths"] += not wrong
            t["worse_paths"] += wrong > need.count("1")
        for i, (x, act) in enumerate(zip(need, strategies[-2])):
            tag = {"00": "old", "01": "wrong", "10": "miss", "11": "hit"}[x+act]
            evidence[r["state"][i] + "_" + tag] += 1
            for kind in edits:
                edit = r[kind][i]
                reason = ("unavailable" if edit == "-" else "same" if edit == act
                          else "better" if edit == x else "worse")
                edits[kind][reason] += 1

    # Evaluate every distinct prefix. Also compare prefixes shared by leaves.
    canon = {}
    for depth in range(1, n+1):
        for letters in product(RAW, repeat=depth):
            word = "".join(letters)
            prior = word[:-1]
            signal = needs(RAW, word)
            r = response(BASE + prior, "0"*5 + signal[:-1], word[-1], True)
            canon[word] = (signal[-1], *r[0], *r[1:4])
            groups = defaultdict(Counter)
            for wire in CABLES:
                tag = needs(wire, word)
                back = word.translate(str.maketrans(wire, RAW))
                found = by_word[back + "5"*(n-depth)][0]
                require(found[:depth] == tag, "translation of physical record")
                groups[tag[:-1]][tag[-1]] += 1
            for c in groups.values():
                classes[depth-1][f"{c['0']}_{c['1']}"] += 1
    for word, (need, acts) in by_word.items():
        r = rows[word]
        for i in range(n):
            recorded = (need[i], *(policy[i] for policy in acts[:-1]),
                        r["state"][i], r["drop"][i], r["swap"][i])
            require(canon[word[:i+1]] == recorded, ("record", word, i))
    return by_word, totals, edits, evidence, classes


def audit(data, n):
    tail = verify_opening(data["opening.json"])
    reader = csv.DictReader(StringIO(data[f"short{n}.csv"]))
    records = list(reader)
    rows = {r["word"]: r for r in records}
    require(len(rows) == len(records) == 4 ** n, "leaf count")
    require(list(rows) == ["".join(p) for p in product(RAW, repeat=n)], "leaf order")
    words, totals, edits, evidence, classes = check_choices(n, rows)
    counts = json.loads(data[f"scores{n}.json"])
    blind = json.loads(data[f"blind{n}.json"])

    def expanded(c):
        return {k: v * 6 for k, v in c.items()}

    require(counts["methods"] == {k: expanded(c) for k, c in totals.items()}, "policies")
    require(counts["changes"] == {k: expanded(c) for k, c in edits.items()}, "edits")
    require(counts["evidence"] == expanded(evidence), "evidence")
    for depth, c in enumerate(classes):
        entry = blind["depths"][depth]
        require(c == entry["classes"], "classes")
        lower = ambiguous = total = 0
        for name, count in c.items():
            x, y = map(int, name.split("_"))
            lower += (x + y - abs(x - y)) // 2 * count
            total += (x+y)*count
            if x*y:
                ambiguous += (x+y)*count
        factor = 4 ** (n-1-depth)
        require(total * factor == len(rows) * 6, "prefixes")
        require(lower * factor == entry["minimum_errors"] and
                ambiguous * factor == entry["ambiguous"], "information bound")
    returns, grid = Counter(), Counter()
    for wanted, policies in words.values():
        use = policies[-2]
        grid.update(dict(worlds=1, events=n, no_need="1" not in wanted,
                         no_departure="1" not in use, first_need="1" in wanted,
                         first_miss="1" in wanted and use[wanted.index("1")] == "0",
                         any_miss=any(x+y == "10" for x, y in zip(wanted, use)),
                         any_wrong=any(x+y == "01" for x, y in zip(wanted, use))))
        triples = sum(wanted[j:j+3] == use[j:j+3] == "101" for j in range(n-2))
        grid["101_windows"] += triples
        grid["101_paths"] += triples > 0
        for j in range(n):
            if wanted[j] == use[j] == "1":
                later = wanted.find("1", j+1)
                if j == n - 1:
                    reason = "ends_on_hit"
                elif later == j + 1:
                    reason = "still_needed_next"
                elif use[j+1] == "1":
                    reason = "failed_return"
                elif later == -1:
                    reason = "back_no_further_need"
                else:
                    reason = "back_then_hit" if use[later] == "1" else "back_then_miss"
                returns[reason] += 1
    require(counts["returns"] == expanded(returns), "return windows")
    require(Counter(counts["grid"]) == expanded(grid), "grid and censoring")
    checker = Audit()
    for wire in CABLES:
        translate = str.maketrans(RAW, wire)
        for sequence, (wanted, choices) in words.items():
            checker.one(tuple(map(int, sequence.translate(translate))),
                        wanted, choices, tail)
    checker.compare(json.loads(data[f"bills{n}.json"]))
    require(sum(checker.diff.values()) == counts["methods"]["consensus"]["hit"],
            "controlled applications")
    return dict(schedules=checker.runs, observations=n*checker.runs,
                controlled=sum(checker.diff.values()),
                nonempty_prefixes=sum(4**k for k in range(1, n+1)))


def files(n):
    sources = ["opening.json", f"short{n}.csv", f"scores{n}.json",
               f"blind{n}.json", f"bills{n}.json"]
    return {k: Path(k).read_text(encoding="utf-8") for k in sources}


if __name__ == "__main__":
    length = int(sys.argv[1])
    print(audit(files(length), length))
