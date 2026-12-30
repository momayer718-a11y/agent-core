"""Reconstruct the choice of rules and forecasts without the plant or live rules code."""

from collections import Counter, defaultdict
from csv import DictReader
from functools import lru_cache
from itertools import combinations, product
import json
from pathlib import Path


def lines(path):
    with Path(path).open(encoding="ascii") as src:
        yield from DictReader(src)


def check(a, b, context):
    if a != b:
        raise ValueError((context, a, b))


@lru_cache(None)
def recode(word, code):
    """Index jobs by (birth date, position) and take the minimum or maximum key."""
    batch = {".": "", "A": "A", "B": "B", "X": code[1:3]}
    arrived = {}
    history = ""
    for t, c in enumerate(word):
        for n, v in enumerate(batch[c]):
            arrived[t, n] = v
        if not arrived:
            history += "."
        else:
            choose = min if code[0] == "F" else max
            history += arrived.pop(choose(arrived))
    return "." + history[:-1] if code.endswith("1") else history


def volume(word):
    return tuple(sum(v in (s, "X") for v in word) for s in "AB")


def training(words):
    no_ties = sorted(w for w in words if "X" not in w)
    needs = Counter(map(volume, no_ties))
    matched = set()
    for w in sorted(words, key=lambda w: (5 - w.count("X"), w)):
        v = volume(w)
        if needs[v]:
            matched.add(w)
            needs[v] -= 1
    check((len(no_ties), len(matched), sum("X" in w for w in matched)), (180, 180, 145), "control")
    check(Counter(map(volume, no_ties)), Counter(map(volume, matched)), "joint volume")
    reader = lines("training.csv")
    for w in sorted(words):
        expected = [w, *map(str, volume(w)), str(int(w in no_ties)), str(int(w in matched))]
        check(list(next(reader).values()), expected, "training membership")
    check(next(reader, None), None, "extra training inputs")
    return {"work": set(words), "quiet": set(no_ties), "matched": matched}


def learn():
    history = defaultdict(dict)
    for r in lines("development.csv"):
        history[r["panel"]][r["word"]] = r["output"]
    subsets = training(next(iter(history.values())).keys())
    table = {(r["panel"], r["sample"], r["recipe"]): list(r.values())[2:] for r in lines("fit.csv")}
    check(len(table), 192, "template count")
    inferred = {}
    for key, records in history.items():
        samples = [(word[:i+1], flag) for word, bits in records.items() for i, flag in enumerate(bits)]
        model = {}
        for kind, n in [("recent", 3), ("current", 1)]:
            count = Counter((prefix[-n:], digit) for prefix, digit in samples)
            model[kind] = {context: [count[context, "0"], count[context, "1"]] for context, _ in count}
        for label, words in subsets.items():
            kept = {}
            for policy, order, lag in product("FL", ("AB", "BA"), "01"):
                code = policy + order + lag
                totals = Counter((state, bit) for w in words for state, bit in
                                 zip(recode(w, code), records[w], strict=True))
                compatible = all(not (totals[v, "0"] and totals[v, "1"]) for v in ".AB")
                if compatible:
                    kept[code] = dict(totals.keys())
                detail = [str(totals[slot, b]) for slot in ".AB" for b in "01"]
                check(table.pop((key, label, code)), [str(len(words)), code, *detail,
                                                      str(int(compatible))], "template fit")
            model[label] = kept
        inferred[key] = model
    check(table, {}, "unaccounted recipes")
    check(inferred, json.loads(Path("rules.json").read_bytes()), "independent rule selection")
    print("independent training subsets, 192 recipe checks and frozen maps", flush=True)
    return inferred


def independent_orders():
    for label, k in (("free", 0), ("even", 2), ("heavy", 4)):
        group = set()
        for x in combinations(range(8), k):
            for a in combinations(sorted(set(range(8)) - set(x)), 2):
                for b in combinations(sorted(set(range(8)) - set(x) - set(a)), 2):
                    group.add("".join("A" if i in a else "B" if i in b else "X" if i in x else "."
                                      for i in range(8)))
        for word in sorted(group):
            yield label, word


def voted(values):
    unique = set(values)
    return unique.pop() if len(unique) == 1 else "?"


def reference(word, model):
    now = [model["current"][v] for v in word]
    recent = [model["recent"][word[:end][-3:]] for end in range(1, len(word)+1)]
    def stable(freq):
        return voted(str(i) for i in (0, 1) if freq[i] > 0)
    answers = {
        "current": "".join(map(stable, now)),
        "vote": "".join("?" if a == b else str(int(b > a)) for a, b in now),
        "recent": "".join(map(stable, recent)),
    }
    for name, rules in (("work", model["work"]), ("quiet", model["quiet"]),
                        ("matched", model["matched"]), ("restart", model["work"])):
        sequences = []
        for code, fmap in rules.items():
            pattern = (recode(word, code) if name != "restart"
                       else "".join(recode(letter, code) for letter in word))
            sequences.append("".join(fmap.get(sym, "?") for sym in pattern))
        answers[name] = ("".join(voted(col) for col in zip(*sequences, strict=True))
                         if sequences else "?" * len(word))
    return answers


def forecasts(models):
    reader = lines("predictions.csv")
    lengths = Counter()
    for group, word in independent_orders():
        lengths[group] += 1
        for panel, model in sorted(models.items()):
            row = {"group": group, "word": word, "panel": panel, **reference(word, model)}
            check(next(reader, None), row, "independent forecast")
    check(next(reader, None), None, "extra forecasts")
    check(dict(lengths), {"free": 420, "even": 2520, "heavy": 420}, "order groups")
    print("independent forecasts for 3360 orders and 8 stations", flush=True)


if __name__ == "__main__":
    learn()
