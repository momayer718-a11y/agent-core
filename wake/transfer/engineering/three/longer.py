"""Held-out clocks. No fitting, model selection or feedback to the learner."""

from fractions import Fraction
from itertools import product
import json

from mechanisms import FAMILIES, scenarios
from trials import ROOT, Book, Run, batches, csv


def scripts():
    for mask in ("111111111111", "001011010111"):
        for work in product(range(2), repeat=12):
            yield "".join(str(2*x+int(g)) for x, g in zip(work, mask, strict=True))


def budgets(book):
    rows = [("device", "target", "policy", "first_runs", "early", "cost", "budget", "expected_early")]
    for kind in FAMILIES:
        for target, modes in [("single", ("single", "decoy", "clean")), ("double", ("double", "clean"))]:
            costs = {p: sum(book.totals[kind, m, p]["cost"] for m in modes) for p in ("one", "free")}
            budget = min(costs.values())
            for p, cost in costs.items():
                score = book.totals[kind, target, p]
                keep = Fraction(budget, cost) if cost else Fraction(1)
                rows.append((kind, target, p, score["first_runs"], score["early"], cost, budget,
                             str(score["early"] * keep)))
    return csv(rows)


def records():
    frozen = json.loads((ROOT / "frozen.json").read_text(encoding="utf-8"))
    book = Book(12)
    for kind in FAMILIES:
        if not frozen[kind]:
            raise ValueError("no fitted graph")
        conditions = scenarios(12, (7, 8, 9), 10, True)
        runs = [Run(word, mode, t) for word in scripts() for mode, t in conditions]
        batches(kind, runs, {"graph": frozen[kind]}, 12, book)
        book.collect(kind, runs)
        del runs
    return {"budget12.csv": budgets(book), **book.results()}


if __name__ == "__main__":
    for name, body in records().items():
        print(name, body.count("\n")-1, len(body))
        with (ROOT / name).open("x", encoding="utf-8") as f:
            f.write(body)
