"""Prepare training tapes and retain every rejection and threshold interval."""

from itertools import product
import json
from pathlib import Path
import subprocess
import sys

from plant import CODES, EMPTY, LAYOUTS, Line, csv, text, walk

FILES = ("frozen.json", "training.csv", "histograms.csv", "cohorts.csv")


def tag(i):
    return "T%02d" % ((37 * i + 11) % 81)


def deployment(i):
    return "H%02d" % ((47 * i + 19) % 81)


def train_tapes(line):
    return [(text(u * 8), text(walk(line.table, EMPTY, u * 8)[1])) for u in product(CODES, repeat=4)]


def records():
    frozen = {}
    training = [("train", "port", "a", "d", "yes", "no", "max_yes", "min_no", "feasible")]
    histograms = [("train", "input", "n0", "n1", "n2", "n3", "common", "majority")]
    cohorts = [("layout", "train", "deploy", "first_identical_tapes", "feasible_in", "feasible_out")]
    seen = {}
    cmd = [sys.executable, "-I", "-B", str(Path(__file__).with_name("learn.py"))]
    with subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True) as learner:
        for i, c in enumerate(LAYOUTS):
            key = tag(i)
            tapes = train_tapes(Line(c))
            print(json.dumps(tapes), file=learner.stdin, flush=True)
            rule, grid, hist = json.loads(learner.stdout.readline())
            frozen[key] = rule
            training.extend((key, *row) for row in grid)
            histograms.extend((key, u, *row, rule["common"][u], rule["majority"][u])
                              for u, row in enumerate(hist))
            group = seen.setdefault(tuple(tapes), text(c))
            cohorts.append((text(c), key, deployment(i), group, len(rule["in"]), len(rule["out"])))
        learner.stdin.close()
        if learner.wait():
            raise RuntimeError("training did not finish")
    return (json.dumps(frozen, sort_keys=True, separators=(",", ":")) + "\n",
            csv(training), csv(histograms), csv(cohorts))


if __name__ == "__main__":
    for name, data in zip(FILES, records(), strict=True):
        print(name, len(data))
        Path(name).write_text(data, encoding="utf-8")
