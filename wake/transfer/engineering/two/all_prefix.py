"""After held-out scoring, test arbitrary clean histories by a finite quotient."""

from collections import defaultdict, deque
import csv as csv_module
from itertools import combinations
import json
from pathlib import Path
import subprocess
import sys

from plant import CODES, EMPTY, Line, csv, text
from score import ROOT, ask, select

FILES = ("global", "pairs")


def quotient(table):
    start = EMPTY, ""
    prefix = {start: ("", "")}
    queue = deque([start])
    while queue:
        x, tail = queue.popleft()
        requests, replies = prefix[x, tail]
        for u, (y, z) in enumerate(table[x]):
            key = z, (tail + str(y))[-4:]
            if key not in prefix:
                prefix[key] = (requests + str(u), replies + str(y))
                queue.append(key)
    return prefix


def check(reader, table, rule):
    cases = quotient(table)
    questions = [(ys, u, None) for _, ys in cases.values() for u in CODES]
    answers = iter(ask(reader, select(rule, "clean"), questions))
    counts = [0, 0, 0]
    witness = None
    for (x, _), (us, ys) in cases.items():
        for u, (y, _) in enumerate(table[x]):
            p = next(answers)
            status = 2 if p == "?" else int(p != str(y))
            counts[status] += 1
            if status == 1 and witness is None:
                witness = (us or "-", ys or "-", u, p, y)
    return len(cases), *counts, *(witness or ("",) * 5)


def distinguish(left, right):
    seen = {(EMPTY, EMPTY)}
    queue = deque([(EMPTY, EMPTY, "", "")])
    while queue:
        x, z, path, log = queue.popleft()
        for u in CODES:
            a, r = left[x][u]
            b, s = right[z][u]
            if a != b:
                return 0, path + str(u), log + str(a), log + str(b)
            if (r, s) not in seen:
                seen.add((r, s))
                queue.append((r, s, path + str(u), log + str(a)))
    return 1, "", "", ""


def records():
    frozen = json.loads((ROOT / "frozen.json").read_text(encoding="utf-8"))
    with (ROOT / "cohorts.csv").open(encoding="utf-8") as source:
        data = list(csv_module.DictReader(source))
    tables = {}
    groups = defaultdict(list)
    score = [("layout", "nodes", "correct", "wrong", "unanswered", "prefix", "replies", "query", "prediction", "truth")]
    pairs = [("left", "right", "same_all_future", "shortest_test", "out_left", "out_right")]
    cmd = [sys.executable, "-I", "-B", str(ROOT / "reader.py")]
    with subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True) as reader:
        for row in data:
            c = row["layout"]
            groups[row["first_identical_tapes"]].append(c)
            tables[c] = Line(tuple(map(int, c))).table
            score.append((c, *check(reader, tables[c], frozen[row["train"]])))
        reader.stdin.close()
        if reader.wait():
            raise RuntimeError("audit worker failed")
    for group in groups.values():
        for a, b in combinations(group, 2):
            pairs.append((a, b, *distinguish(tables[a], tables[b])))
    return csv(score), csv(pairs)


if __name__ == "__main__":
    for name, data in zip(FILES, records(), strict=True):
        print(name, data.count("\n") - 1, len(data))
        (ROOT / (name + ".csv")).write_text(data, encoding="utf-8")
