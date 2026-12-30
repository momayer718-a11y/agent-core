"""Obtain all forecasts in a fresh reader, then reveal and score the holdout."""

from collections import Counter, defaultdict
from functools import cache
import json
from pathlib import Path
import subprocess
import sys

from press import DEVELOPMENT, layouts, run, table, words
from renewal import anchor


ROOT = Path(__file__).resolve().parent
METHODS = ("paired", "single", "complement", "sorted")


def fresh_reader(rule, labels, orders):
    # Only the forecast program itself and a JSON request are supplied.
    code = (ROOT / "forecast.py").read_text(encoding="utf-8")
    job = json.dumps(dict(rules=rule, layouts=labels, words=orders))
    launched = subprocess.run(
        [sys.executable, "-I", "-S", "-B", "-c", code], input=job,
        text=True, capture_output=True, check=True,
    )
    return json.loads(launched.stdout)


def mechanism(layout, order, skip=False, renamed=False):
    """Full model. Track only the old plate's slot and the visible colours."""
    slot = 0
    stayed = True
    for mark in order:
        if mark == ("y" if renamed else "x"):
            layout = layout[1:] + layout[:1]
            slot = (slot - 1) % 4
        elif not skip or layout[0] != layout[1]:
            layout = layout[1] + layout[0] + layout[2:]
            if slot < 2:
                slot = 1 - slot
        stayed &= slot == 0
    return layout[0], slot == 0, stayed


@cache
def reuse_imprint(first, last, length):
    # Deliberately weak evidence. Two colour codes for four different plates.
    rows = [dict(seq=1, epoch=1, state="verified", evidence=first * 64)]
    rows.extend(dict(seq=i + 2, epoch=1, state="unknown", evidence=None)
                for i in range(length))
    rows.append(dict(seq=length + 2, epoch=1, state="verified", evidence=last * 64))
    return anchor(rows) == 1


def majority(observations):
    """Retrospective ceiling for a partition, giving ties to either bit."""
    right = sum(max(counts) for counts in observations.values())
    return [right, sum(map(sum, observations.values())) - right, 0]


def consensus(values):
    unique = set(values)
    return next(iter(unique)) if len(unique) == 1 else None


def choice_row(word, batch):
    row = [word]
    for method in METHODS:
        result = batch[method]
        row.extend(["/".join(map(str, result["sources"])), result["prints"],
                    "?" if result["stayed"] is None else int(result["stayed"])])
    return row


def score():
    labels = [s for s in layouts() if s not in DEVELOPMENT]
    orders = list(words(9, 12))
    if len(labels) != 13 or len(orders) != 7680:
        raise ArithmeticError("unexpected holdout")
    rules = json.loads((ROOT / "rules.json").read_text(encoding="utf-8"))
    guesses = fresh_reader(rules, labels, orders)
    choices = [["word"] + [method + "_" + field
                          for method in METHODS for field in ("columns", "prints", "stayed")]]
    products = defaultdict(lambda: [0, 0, 0])
    groups = defaultdict(lambda: defaultdict(lambda: [0, 0]))
    identities = defaultdict(lambda: [0] * 6)
    twins = Counter()
    witness = {}

    for word, batch in zip(orders, guesses, strict=True):
        n = len(word)
        choices.append(choice_row(word, batch))
        inferred = [consensus(j == 0 for j in batch["paired"]["sources"]),
                    batch["paired"]["stayed"]]
        for j, label in enumerate(labels):
            first = run(label, word)
            second = run(label, word, skip_equal=True)
            changed = run(label, word, renamed=True)
            model_a = mechanism(label, word)
            model_b = mechanism(label, word, skip=True)
            switched = mechanism(label, word, renamed=True)
            if first[0] != second[0]:
                raise ArithmeticError("different visible products in the twin machines")

            for world, outcome, model in (("normal", first, model_a), ("renamed", changed, switched)):
                truth = outcome[0]
                for method in (*METHODS, "known"):
                    guess = model[0] if method == "known" else batch[method]["prints"][j]
                    index = 2 if guess == "?" else int(guess != truth)
                    products[world, n, method][index] += 1
                for bound, key in (("head", label), ("counts", (label, word.count("y"))),
                                   ("counts_last", (label, word.count("y"), word[-1]))):
                    groups[world, n, bound][key][int(truth)] += 1

            reuse = reuse_imprint(label[0], first[0], n)
            count = label.count(label[0])
            pair = (count, reuse, first[1] != second[1], first[1] == 0,
                    second[1] == 0, first[2], second[2])
            twins[pair] += 1
            witness.setdefault(pair, (word, label))
            for world, outcome, model in (("A", first, model_a), ("B", second, model_b)):
                for k, target in enumerate(("home", "stayed")):
                    truth = outcome[1] == 0 if k == 0 else outcome[2]
                    values = {"same_print": reuse, "paired": inferred[k], "known": model[k + 1],
                              "unanimous": consensus([model_a[k + 1], model_b[k + 1]])}
                    for method, guess in values.items():
                        i = 4 if guess is None else 0 if guess else 2
                        identities[world, target, method][i + int(not truth)] += 1

    products.update({key: majority(values) for key, values in groups.items()})
    for (world, n, method), row in list(products.items()):
        if sum(row) != 13 * 2**n:
            raise ArithmeticError("missing product")
        total = products[world, 0, method]
        for j, value in enumerate(row):
            total[j] += value
    if sum(twins.values()) != 99840 or any(sum(row) != 99840 for row in identities.values()):
        raise ArithmeticError("missing histories")

    product_rows = [["world", "length", "method", "correct", "wrong", "abstain"]]
    product_rows.extend([world, n or "all", method, *values]
                        for (world, n, method), values in sorted(products.items()))
    identity_rows = [["world", "target", "method", "tp", "fp", "fn", "tn",
                      "unanswered_yes", "unanswered_no"]]
    identity_rows.extend([*key, *values] for key, values in sorted(identities.items()))
    twin_rows = [["multiplicity", "same_print", "sources_differ", "home_a", "home_b",
                  "stayed_a", "stayed_b", "cases", "first_word", "first_layout"]]
    twin_rows.extend([*map(int, key), twins[key], *witness[key]] for key in sorted(twins))
    return {"choices.csv": table(choices), "products.csv": table(product_rows),
            "identity.csv": table(identity_rows), "twins.csv": table(twin_rows)}


if __name__ == "__main__":
    for name, text in score().items():
        if name != "choices.csv":
            print(text, end="")
