"""Preregistered replacements, missing observations and explicit assumptions.

Run from the product checkout with Python 3.11 or later. --check compares
all rows to the saved result. No network, hardware or external model.
"""

import argparse
from itertools import product
import json
from pathlib import Path
import random
import sys

from study import teacher, held_stream, tally

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from corework.forecast import compile_table, forecast
from corework.learner import fit
from corework.selection import select

HERE = Path(__file__).resolve().parent
SIZES = (1, 2, 4)
REPLACEMENTS = ((1, 2), (2, 1), (2, 4), (4, 2))
WORDS = ["".join(w) for w in product("ab", repeat=9)]


def assumptions(family, sizes):
    """External information. Neither training implementation gets this table."""
    table = {}
    initial = []
    for n in sizes:
        if family == "bin":
            initial.append(f"C{n}.0")
            for level in range(n + 1):
                row = {}
                for q in "ab":
                    step = 1 if q == "a" else -1
                    ok = 0 <= level + step <= n
                    row[q] = ["y" if ok else "x", f"C{n}.{level + step if ok else level}"]
                table[f"C{n}.{level}"] = row
        else:
            initial.append("D" + "a" * n)
            for cells in product("ab", repeat=n):
                s = "".join(cells)
                table["D" + s] = {q: ["xy"[s[0] != q], "D" + s[1:] + q] for q in "ab"}
    return {"starts": initial, "model": table}


def training(family, size, words):
    return [
        {"run": f"r{i}", "steps": teacher(word, family, size)} for i, word in enumerate(words)
    ]


def twins():
    words = ["abab", "aabb", "aababb"]
    first, second = (training("bin", n, words) for n in (2, 3))
    if first != second:
        raise AssertionError("different training observations")
    case = {"history": held_stream("aa", "bin", 2), "query": "a"}
    if case["history"] != held_stream("aa", "bin", 3):
        raise AssertionError("different prefix")
    guess = forecast(compile_table(fit(first)), case, assumptions("bin", (2, 3)))
    actual = [held_stream("aaa", "bin", n)[-1][1] for n in (2, 3)]
    return {
        "training": words,
        "identical_records": True,
        "case": case,
        "learned": guess["observed"],
        "possible": guess["compatible"]["outputs"],
        "combined": guess["output"],
        "actual": actual,
    }


def cases(family, n, mask):
    for word in WORDS:
        history = held_stream(word[:-1], family, n)
        if mask == "last_reply":
            history[-1][1] = None
        if mask == "fourth_step":
            history[3] = [None, None]
        yield {"history": history, "query": word[-1]}


def evaluate(family, source, dest, reader, selected, mask):
    family_model = assumptions(family, SIZES)
    old = assumptions(family, [source])
    predictions = {
        k: [] for k in ("suffix", "known_family", "both", "old_only_guard", "selected")
    }
    outputs = []
    for case in cases(family, dest, mask):
        guard = forecast(reader, case, family_model)
        outputs.append(guard["compatible"]["outputs"])
        predictions["suffix"].append(guard["observed"]["output"])
        predictions["known_family"].append(outputs[-1][0] if len(outputs[-1]) == 1 else None)
        predictions["both"].append(guard["output"])
        predictions["old_only_guard"].append(forecast(reader, case, old)["output"])
        predictions["selected"].append(forecast(selected, case)["output"])
    truth = [held_stream(w, family, dest)[-1][1] for w in WORDS]
    if truth != [teacher(w, family, dest)[-1][1] for w in WORDS]:
        raise AssertionError("implementations disagree")
    if any(v not in candidates for v, candidates in zip(truth, outputs, strict=True)):
        raise AssertionError("the supplied family omitted a true reply")
    result = {name: tally(truth, p) for name, p in predictions.items()}
    result["first_wrong"] = {
        k: next(
            (
                w
                for w, t, v in zip(WORDS, truth, batch, strict=True)
                if v is not None and v != t
            ),
            None,
        )
        for k, batch in predictions.items()
    }
    return result


def run():
    rng = random.Random(8173)
    words = ["".join(rng.choice("ab") for _ in range(15)) for _ in range(96)]
    summary = {
        "counterexample": twins(),
        "training_runs": len(words),
        "seed": 8173,
        "cases_per_condition": len(WORDS),
        "choices": {},
        "settings": {},
    }
    for family in ("lag", "bin"):
        for n in SIZES:
            episodes = training(family, n, words)
            reader = compile_table(fit(episodes))
            subset = select(episodes, 72, ["a", "x"])
            selected = compile_table(subset)
            summary["choices"][family + str(n)] = {k: subset[k] for k in ("validation", "mask")}
            for dest in [n] + [v for u, v in REPLACEMENTS if u == n]:
                key = f"{family}{n}_to_{dest}"
                summary["settings"][key] = {
                    mask: evaluate(family, n, dest, reader, selected, mask)
                    for mask in ("complete", "last_reply", "fourth_step")
                }
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    text = json.dumps(run(), indent=2) + "\n"
    if parser.parse_args().check:
        if (HERE / "transfer.json").read_text(encoding="utf-8") != text:
            raise SystemExit("transfer results differ")
        print("All replacement and missing-cell results reproduced")
    else:
        print(text, end="")
