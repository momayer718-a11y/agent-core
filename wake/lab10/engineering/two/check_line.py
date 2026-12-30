"""Independent checks using scheduled finish dates and all legal service orders."""

from collections import Counter
from csv import DictReader
from functools import lru_cache
from itertools import product
from pathlib import Path

PORTS = {
    "p0": "BA1", "p1": "AB0", "p2": "BB0", "p3": "AA1",
    "p4": "AA0", "p5": "BB1", "p6": "AB1", "p7": "BA0",
}


def rows(name):
    with Path(name).open(encoding="ascii") as stream:
        yield from DictReader(stream)


def match(x, y, case):
    if x != y:
        raise ValueError(("unexpected result", case, x, y))


def calendar(word, priority, extra=False):
    """Schedule jobs directly, including the hypothetical finish times past the window."""
    jobs = []
    previous = -1
    for t, symbol in enumerate(word):
        batch = {"X": "AB" if priority == "A" else "BA", ".": ""}.get(symbol, symbol)
        if extra and t == 4:
            batch = "H" + batch
        for name in batch:
            previous = max(t, previous + 1)
            jobs.append((previous, name, previous - t))
    horizon = range(len(word))
    arrivals = {t: name for t, name, _ in jobs}
    delays = {t: str(age) for t, _, age in jobs}
    done = "".join(arrivals.get(t, ".") for t in horizon)
    wait = "".join(delays.get(t, ".") for t in horizon)
    tail = "".join(who for t, who, _ in jobs if t not in horizon)
    return done, wait, tail or "-"


def flags(symbols, name, lag):
    true = {i + lag for i, c in enumerate(symbols) if c in ("X", name)}
    return "".join(str(int(i in true)) for i in range(len(symbols)))


def explain(sequence, y, lags=(0, 1)):
    return {c + str(lag) for c in "AB" for lag in lags if flags(sequence, c, lag) == y}


@lru_cache(None)
def arbitrary(word):
    """Every possible work-conserving single service, without FIFO."""
    futures = {(0, 0, "")}
    for incoming in word:
        layer = set()
        for a, b, past in futures:
            a += incoming in "AX"
            b += incoming in "BX"
            if a:
                layer.add((a - 1, b, past + "A"))
            if b:
                layer.add((a, b - 1, past + "B"))
            if not (a or b):
                layer.add((0, 0, past + "."))
        futures = layer
    return tuple(past for _, _, past in futures)


def drain(word, done, y):
    possible = set()
    for d in (0, 1):
        if d and y[0] == "1":
            continue
        seen = y[d:]
        if any(done[t] == "." and flag == "1" for t, flag in enumerate(seen)):
            continue
        limits = []
        for end in range(1, len(seen) + 1):
            batch = word[:end].replace("X", "AB").replace(".", "")
            if len(batch) == len(done[:end].replace(".", "")):
                limits.append((batch, seen[:end].count("1")))
        for name in "AB":
            if all(batch.count(name) == total for batch, total in limits):
                possible.add(name + str(d))
    return possible


def encode(group):
    return "|".join(sorted(group)) or "-"


def development():
    reader = rows("development.csv")
    results = {}
    extra = Counter()
    for x in product(".ABX", repeat=5):
        word = "".join(x)
        if "X" not in word and ("A" not in word or "B" not in word):
            continue
        for key, (priority, source, digit) in PORTS.items():
            done, ages, tail = calendar(word, priority)
            observed = flags(done, source, int(digit))
            parallel = flags(word, source, int(digit))
            pending = digit == "1" and done[-1] == source
            closed = tail == "-" and not pending
            values = {
                "parallel_fixed": explain(word, parallel, range(5)),
                "fixed": explain(word, observed, range(5)),
                "drain": drain(word, done, observed),
                "prefix": set().union(*(explain(s, observed) for s in arbitrary(word))),
                "known": explain(done, observed),
            }
            want = dict(word=word, panel=key, first=priority, source=source, lag=digit,
                        done=done, wait=ages, tail=tail, pending=str(int(pending)),
                        output=observed, parallel=parallel,
                        **{k: encode(v) for k, v in values.items()})
            match(next(reader, None), want, (word, key))
            if not values["known"] <= values["prefix"] <= values["drain"]:
                raise ValueError("nesting failed")
            extra["queued"] += tail != "-"
            extra["pending"] += pending
            extra["silent"] += "1" not in observed
            extra["variable"] += len({a for a, who in zip(ages, done) if who == source}) > 1
            for rule, options in values.items():
                names = {pair[0] for pair in options}
                parts = ["all"]
                if rule != "parallel_fixed":
                    parts.append("closed" if closed else "cut")
                for part in parts:
                    results.setdefault((rule, part), []).append(
                        (len(options), len(names), source in names, source + digit in options))
    match(next(reader, None), None, "extra development rows")
    match(dict(extra), dict(queued=4496, pending=1732, silent=220, variable=3124), "end effects")
    for row in rows("dev_counts.csv"):
        rule, part = row["rule"], row["part"]
        raw = results.pop((rule, part))
        count, names, valid, paired = zip(*raw)
        expected = [len(raw), sum(count), names.count(0), valid.count(True) - names.count(2),
                    valid.count(False) - names.count(0), names.count(2), valid.count(False),
                    count.count(1), paired.count(False) if rule != "fixed" else "NA"]
        match(list(row.values())[2:], list(map(str, expected)), (rule, part))
    match(results, {}, "missing development groups")
    print("independent FIFO dates, all legal orders and 7688 comparisons", flush=True)


def shifts():
    reader = rows("shifts.csv")
    stats = Counter()
    variable = Counter()
    for number in range(4096):
        pulses = format(number, "012b")
        word = "".join({"00": ".", "10": "A", "01": "B", "11": "X"}[a + b]
                       for a, b in zip(pulses, "0" + pulses[:-1]))
        row = next(reader)
        match((row["pulses"], row["word"]), (pulses, word), "shift input")
        onset = pulses.find("11")
        for key in ("direct", "A_split", "B_split"):
            if key == "direct":
                done = word
            else:
                p = key[0]
                done, ages, tail = calendar(word, p)
                changed = "".join(s for s in "AB" if
                                  len(set(a for a, c in zip(ages, done) if c == s)) >= 2) or "-"
                match((row[p+"_done"], row[p+"_tail"], row[p+"_variable"]),
                      (done, tail, changed), (pulses, p))
                variable[p] += changed == "AB"
            a, b = flags(done, "A", 1), flags(done, "B", 0)
            if key != "direct":
                match((row[p+"_lateA"], row[p+"_nowB"]), (a, b), (pulses, p))
            split = -1 if a == b else min(t for t in range(12) if a[t] != b[t])
            match(int(row[key]), split, key)
            match(split, onset + 1 if key == "A_split" and onset >= 0 else -1, "onset")
            stats[key, split] += 1
    match(next(reader, None), None, "extra shifts")
    match(dict(variable), {"A": 2715, "B": 3520}, "both variable")
    expected = {(k, t): stats[k, t] for k in ("direct", "A_split", "B_split")
                for t in range(-1, 12)}
    for r in rows("shift_counts.csv"):
        key = r["condition"], int(r["first_difference"])
        match(int(r["words"]), expected.pop(key), key)
    match(expected, {}, "missing split counts")
    print("independent 4096 arrival patterns and first differences", flush=True)


if __name__ == "__main__":
    development()
    shifts()
