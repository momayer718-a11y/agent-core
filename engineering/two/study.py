"""Blind suffix transfer. Run with --dev or --held, optionally --check."""

import argparse
from collections import Counter, deque
from itertools import product
import json
from pathlib import Path
import random
import subprocess
import sys
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from corework.learner import fit

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
RENAME = {"a": "north", "b": "south", "x": "red", "y": "blue"}
OUT = {"x": "y", "y": "x"}


def teacher(word, family, n):
    """During training run a shift register or keep a bounded list."""
    pending = deque(["a"] * n)
    stock = []
    steps = []
    for q in word:
        if family == "lag":
            signal = pending.popleft() != q
            pending.append(q)
        elif q == "a":
            signal = len(stock) < n
            if signal:
                stock.append(1)
        else:
            signal = bool(stock)
            if signal:
                stock.pop()
        steps.append([q, "y" if signal else "x"])
    return steps


def held_stream(word, family, n):
    """Separate implementation. Return the prefix and a deferred final observation."""
    level = 0
    pairs = []
    for i, q in enumerate(word):
        if family == "lag":
            lit = q != (word[i - n] if i >= n else "a")
        else:
            after = max(0, min(n, level + (1 if q == "a" else -1)))
            lit = after != level
            level = after
        pairs.append([q, "yx"[not lit]])
    return pairs


def nominate(words, family, n):
    episodes = [{"run": f"r{i}", "steps": teacher(w, family, n)} for i, w in enumerate(words)]
    counter = {
        q: Counter(y for episode in episodes for x, y in episode["steps"] if x == q)
        for q in "ab"
    }
    majority = {q: min("xy", key=lambda y: -counter[q][y]) for q in "ab"}
    return fit(episodes, depth=6, min_runs=2), majority


def recipient(model, cases):
    # A new process receives no generator, seeds, state labels or final outcomes.
    worker = """import json, sys
sys.path.insert(0, '.')
from corework.learner import Predictor
m,cases=json.load(sys.stdin)
p=Predictor(m)
rows=[]
for past,q in cases:
    def read(h,query):
        return p.predict(h,query,start=False)["output"]
    rows.append([read(past,q),read([],q),read(past[1:]+past[:1],q),read(past,"unseen")])
json.dump(rows,sys.stdout)
"""
    with TemporaryDirectory() as d:
        target = Path(d) / "corework"
        target.mkdir()
        for file in ("__init__.py", "learner.py", "contract.py"):
            (target / file).write_bytes((ROOT / "corework" / file).read_bytes())
        p = subprocess.run(
            [sys.executable, "-I", "-B", "-c", worker],
            cwd=d,
            input=json.dumps([model, cases]),
            text=True,
            check=True,
            stdout=subprocess.PIPE,
            timeout=240,
        )
        return json.loads(p.stdout)


def remap(model):
    table = json.loads(json.dumps(model))
    for row in table["rules"]:
        row["query"] = RENAME[row["query"]]
        row["past"] = [[RENAME[x], RENAME[y]] for x, y in row["past"]]
        row["support"] = {RENAME[token]: count for token, count in row["support"].items()}
    return table


def tally(actual, guesses):
    counts = {"right": 0, "wrong": 0, "held": 0}
    for truth, guess in zip(actual, guesses, strict=True):
        key = "held" if guess is None else "right" if truth == guess else "wrong"
        counts[key] += 1
    return counts


def test(words, queries, family, n):
    model, baseline = nominate(words, family, n)
    cases = [[held_stream(w[:-1], family, n), w[-1]] for w in queries]
    rows = recipient(model, cases)
    trans = [[[[RENAME[x], RENAME[y]] for x, y in p], RENAME[q]] for p, q in cases]
    renamed = recipient(remap(model), trans)
    if any(
        [RENAME.get(v) for v in src] != dest for src, dest in zip(rows, renamed, strict=True)
    ):
        raise AssertionError("renaming changed behavior")
    truth = []
    for w in queries:
        observed = held_stream(w, family, n)
        if observed != teacher(w, family, n):
            raise AssertionError("generator disagreement")
        truth.append(observed[-1][1])
    full, empty, rotated, unknown = zip(*rows, strict=True)
    if any(v is not None for v in unknown):
        raise AssertionError("unknown symbol accepted")
    base = [baseline[w[-1]] for w in queries]
    where = [i for i, v in enumerate(full) if v is not None]
    failures = [i for i in where if full[i] != truth[i]]
    return {
        "rules": len(model["rules"]),
        "carried": tally(truth, full),
        "no_prefix": tally(truth, empty),
        "majority": tally(truth, base),
        "matched_majority": tally([truth[i] for i in where], [base[i] for i in where]),
        "rotated": tally(truth, rotated),
        "hidden_flip": tally([OUT[y] for y in truth], full),
        "first_wrong": None if not failures else queries[failures[0]],
        "renamed_equal": len(renamed),
        "unknown_symbol_held": len(unknown),
    }


def run(held):
    seed, num, length, width, sizes = (
        (39071, 256, 16, 12, (1, 2, 4, 6)) if held else (71, 32, 11, 7, (1, 3))
    )
    rng = random.Random(seed)
    words = ["".join(rng.choice("ab") for _ in range(length)) for _ in range(num)]
    queries = ["".join(q) for q in product("ab", repeat=width)]
    results = {
        family + str(n): test(words, queries, family, n)
        for family in ("lag", "bin")
        for n in sizes
    }
    return {
        "seed": seed,
        "training_runs": num,
        "length": length,
        "unique_training_words": len(set(words)),
        "prefix_plus_final": width,
        "cases_per_setting": len(queries),
        "settings": results,
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    select = p.add_mutually_exclusive_group(required=True)
    select.add_argument("--dev", action="store_true")
    select.add_argument("--held", action="store_true")
    p.add_argument("--check", action="store_true")
    a = p.parse_args()
    text = json.dumps(run(a.held), indent=2) + "\n"
    if a.check:
        target = HERE / ("counts.json" if a.held else "dev.json")
        if text != target.read_text(encoding="utf-8"):
            raise SystemExit("result mismatch")
        print("Observation transfer and all controls reproduced")
    else:
        print(text, end="")
