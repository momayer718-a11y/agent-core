"""Alternate scoring oracles. This file does not import the experiment."""

from collections import Counter, defaultdict
from functools import lru_cache
from itertools import groupby, product
from pathlib import Path
import csv
import json

ROOT = Path(__file__).resolve().parent
KINDS = ("switch", "pair")
WORDS = "01234567"
MIX = "123456"


def require(ok, detail):
    if not ok:
        raise ValueError(detail)


def rows(name):
    with (ROOT / name).open() as f:
        yield from csv.DictReader(f)


def mirror(s):
    return s.translate(str.maketrans("01234567", "04261537"))


def total(kind, s):
    line = "".join(format(int(q), "03b") for q in s)
    groups = [len(list(g)) for _, g in groupby(line)]
    return len(groups) if kind == "switch" else sum((n+1)//2 for n in groups)


@lru_cache(maxsize=20000)
def usage(kind, s):
    levels = [total(kind, s[:j]) for j in range(len(s)+1)]
    return tuple(b-a for a, b in zip(levels, levels[1:]))


def text(tape):
    return "".join(map(str, tape))


def signals(view, n):
    # (availability boundary, indices of charges in one incoming receipt)
    if view == "nominal":
        return ()
    if view == "two":
        return tuple((i+2, (i, i+1)) for i in range(0, n-1, 2))
    return tuple((j+1+int(view == "delay"), (j,)) for j in range(n)
                 if (view != "odd" or j % 2 == 0) and (view != "delay" or j < n-1))


def check_training():
    histories = set()
    local = defaultdict(set)
    for item in rows("old.csv"):
        kind, s = item["device"], item["work"]
        histories.add((kind, s))
        tape = usage(kind, s)
        require(text(tape) == item["charges"] and item["labels"] == "NNN", item)
        for i, q in enumerate(s):
            local[kind, s[i-1] if i else "-", q].add(tape[i])
    require(histories == {(kind, "".join(s)) for kind in KINDS for s in product(WORDS, repeat=3)},
            "coverage of old runs")
    rules = json.loads((ROOT / "rule.json").read_text())
    for (kind, prev, q), options in local.items():
        require(rules[kind]["table"][prev][q] == [sorted(options), q], "observed pair")
        require(rules[kind]["old"][q] == "N", "old label")
    return local


def first_delta(x, y):
    return min((i+1 for i in range(len(x)) if x[i] != y[i]), default=0)


def check_record(row, local, views, methods):
    kind, s = row["device"], row["work"]
    sync, route, flip = (int(row[k]) for k in ("sync", "route", "renamed"))
    alt = s if sync else mirror(s)
    wires = (s, alt)
    costs = [usage(kind, stream) for stream in wires]
    raw = costs[route]
    require(row["line0"] == text(costs[0]) and row["line1"] == text(costs[1])
            and row["billed"] == text(raw), "charge tape")
    require(row["impact"] == ("101", "011")[route], "single influence")
    require(row["nominal"] == text(total(kind, q) for q in s)
            == text(total(kind, q) for q in alt), "fresh amount")
    require(int(row["word_split"]) == first_delta(s, alt)
            and int(row["bill_split"]) == first_delta(*costs), "physical split")
    other = wires[1-route]
    n = len(s)
    for v in views:
        arrival = short = 0
        for seen, cells in signals(v, n):
            actual = sum(raw[i] for i in cells)
            if actual != sum(costs[1-route][i] for i in cells):
                arrival = arrival or seen
            permitted = [local[kind, other[i-1] if i else "-", other[i]] for i in cells]
            if not any(sum(x) == actual for x in product(*permitted)):
                short = short or seen
        require(arrival == int(row["seen_"+v]), ("receipt", row))
        for m in methods:
            at = short if m == "short" else arrival
            hit = "ab"[(route+flip) % 2]
            expected = "?"*at + hit*(n+1-at) if at else "?"*(n+1)
            require(row[m+"_"+v] == expected, ("reconstructed choice", m, v, s, expected, row))
    return raw


def tally_one(stats, row, t, receipt, owner, k, choice):
    # owner is a line number, or a description of a non-singleton dependency.
    issued = choice is not None
    correct = issued and owner == choice
    early = issued and t != 0 and k < t
    stats["runs"] += 1
    stats["t_runs" if t else "clean"] += 1
    stats["choices" if issued else "pending"] += 1
    if issued and not correct:
        stats["wrong"] += 1
        stats["joint" if owner == "gate" else "inactive"] += 1
    if issued and not t:
        stats["clean_called"] += 1
        stats["false_stop"] += k < len(row["work"])
    if not t:
        return
    if early and correct:
        stats["early_ok"] += 1
        stats["lead"] += t-k
        return
    stats["missed"] += 1
    if early:
        stats["wrong_choice"] += 1
        stats["early_wrong"] += 1
        stats["false_stop"] += 1
    else:
        stats["late"] += issued
        for j, name in ((int(row["word_split"]), "no_word_split"),
                        (int(row["bill_split"]), "same_bill"),
                        (receipt, "not_seen"), (0, "still_open")):
            if j == 0 or j >= t:
                stats[name] += 1
                break


def votes(work, renamed, noisy, k):
    if not k:
        return (None, None, None)
    if not noisy:
        return (renamed,)*3
    aux = [int(c >= "4") for c in work[:k]]
    busy = renamed if 2*sum(aux) == k else int(2*sum(aux) > k)
    return aux[-1], busy, renamed


def add_scores(data, row, key, view, method, t, owner, compare):
    path = row[method+"_"+view]
    slot = int(row["renamed"])
    k = len(path) - len(path.lstrip("?"))
    if k == len(path):
        k, choice = None, None
    else:
        choice = (slot + int(path[k] == "b")) % 2
    seen = int(row["seen_"+view])
    for noise in (False, True):
        tally_one(data[key+("reader",)], row, t, seen, owner, k, choice)
        if compare:
            for label, v in zip(("last", "busy", "name"), votes(row["work"], slot, noise, k)):
                tally_one(data[key+(label,)], row, t, seen, owner, k, v)
            for label, v in zip(("first_last", "first_busy"), votes(row["work"], slot, noise, 1)):
                tally_one(data[key+(label,)], row, t, seen, owner, 1, v)


def check_scores(name, key_names, expected):
    remaining = dict(expected)
    for row in rows(name):
        key = tuple(row.pop(k) for k in key_names.split())
        actual = remaining.pop(key)
        require(actual.keys() <= row.keys(), ("fields", key))
        for field, value in row.items():
            require(actual[field] == int(value), (key, field, actual[field], value))
    require(not remaining, ("missing", name))


def first(tape, stock):
    return next((k for k in range(1, len(tape)+1) if sum(tape[:k]) > stock), 0)


def check_develop(local):
    expected = {(kind, "".join(s), str(r), str(f))
                for kind in KINDS for s in product(MIX, repeat=4) for r in range(2) for f in range(2)}
    counts = defaultdict(Counter)
    examples = json.loads((ROOT / "dev_examples.json").read_text())
    for row in rows("dev_log.csv"):
        kind = row["device"]
        expected.remove((kind, row["work"], row["route"], row["renamed"]))
        tape = check_record(row, local, ("nominal", "each"), ("short",))
        t = first(tape, 7)
        require(t == int(row["T7"]), "development cutoff")
        for view in ("nominal", "each"):
            key = kind, "7", "short", view
            add_scores(counts, row, key, view, "short", t, int(row["route"]), True)
        for label in list(examples):
            if row == {k: str(v) for k, v in examples[label].items()}:
                del examples[label]
    require(not examples and not expected, "development records")
    check_scores("dev_summary.csv", "device stock rule view method", counts)


def check_machines():
    # In the real devices the useful physical memory is empty, black or white.
    # Derive it from the suffix of a run, independently of the merge procedure.
    rules = json.loads((ROOT / "states.json").read_text())
    for kind, rule in rules.items():
        labels = {None: rule["start"]}
        def transition(memory, w):
            seq = (memory or "") + format(int(w), "03b")
            lengths = [len(list(g)) for _, g in groupby(seq)]
            if kind == "switch":
                return len(lengths)-int(memory is not None), seq[-1]
            credit = seq[-1] if lengths[-1] % 2 else None
            return sum((x+1)//2 for x in lengths)-int(memory is not None), credit
        for q in WORDS:
            value, memory = transition(None, q)
            vals, dest = rule["table"][rule["start"]][q]
            require(vals == [value] and labels.setdefault(memory, dest) == dest, "first use")
        require(len(set(labels.values())) == len(rule["table"]) == 3, "physical states")
        for mem, label in labels.items():
            for q in WORDS:
                value, dest = transition(mem, q)
                require(rule["table"][label][q] == [[value], labels[dest]], "transition")
    return rules


def check_causes(workloads):
    expected = {(d, w, str(line)) for d in KINDS for w in workloads for line in range(2)}
    for row in rows("causes.csv"):
        d, s, route = row["device"], row["work"], row["route"]
        expected.remove((d, s, route))
        tape = usage(d, (s, mirror(s))[int(route)])
        require(row["billed"] == text(tape), "wrong external charge")
        # Enumerate physical presence directly. A surviving spare can reproduce
        # the manifest, and a bypass can operate even in the absence of both.
        presence = ({"1"}, {"0"}, set())
        for case in ("single", "gate", "spare", "bypass"):
            result = ""
            for p in presence:
                delivered = {"single": route in p, "gate": len(p) == 2,
                             "spare": bool(p), "bypass": True}[case]
                received = tape if delivered else ()
                result += str(int(tape != received))
            require(row[case] == result, ("counterfactual", row))
    require(not expected, "causal replicas")


def check_transfer(local):
    check_machines()
    streams = {"".join(p) for p in product(MIX, "07", "07", MIX, MIX)}
    check_causes(streams)
    expected = {(kind, s, r, f, sync) for kind, s, r, f, sync in
                product(KINDS, streams, "01", "01", "01")}
    data = defaultdict(Counter)
    views = ("nominal", "each", "delay", "odd", "two")
    readers = ("short", "state")
    examples = json.loads((ROOT / "evidence.json").read_text())
    anomalies = Counter()
    for row in rows("test_log.csv"):
        kind, route, sync = row["device"], int(row["route"]), int(row["sync"])
        expected.remove((kind, row["work"], row["route"], row["renamed"], row["sync"]))
        tape = check_record(row, local, views, readers)
        for name in list(examples):
            if row == {k: str(v) for k, v in examples[name].items()}:
                del examples[name]
        if not sync:
            if row["seen_two"] == "0" and row["bill_split"] != "0":
                anomalies[kind, "hidden", int(row["bill_split"])] += 2
            for i in (0, 2):
                a, b = (row[key][i:i+2] for key in ("line0", "line1"))
                if a != b and sum(map(int, a)) == sum(map(int, b)):
                    anomalies[kind, "cancel", i] += 2
        for stock in (7, 9):
            t = first(tape, stock)
            require(t == int(row[f"T{stock}"]), "test cutoff")
            layout = "sync" if sync else "single"
            for view in (("each",) if sync else views):
                for method in readers:
                    key = layout, kind, str(stock), method, view
                    add_scores(data, row, key, view, method, t, route, True)
            if not sync:
                for twin in ("gate", "spare", "bypass"):
                    key = twin, kind, str(stock), "state", "each"
                    add_scores(data, row, key, "each", "state", t, twin, False)
    require(not expected and not examples, "held-out samples or examples")
    require(anomalies == {("switch", "hidden", 5): 512, ("pair", "hidden", 5): 1216,
                          ("pair", "cancel", 2): 384}, anomalies)
    check_scores("held.csv", "layout device stock rule view method", data)


def run_tape(kind, stream):
    letters = "".join(format(int(w), "03b") for w in stream)
    bills = [0]*len(stream)
    start = 0
    for _, run in groupby(letters):
        length = len(list(run))
        for pos in range(start, start+length, 2 if kind == "pair" else length):
            bills[pos//3] += 1
        start += length
    total_used, totals = 0, []
    for n in bills:
        total_used += n
        totals.append(total_used)
    return bills, totals


def period_metrics(acc, t, votes_correct, k, split):
    acc["runs"] += 4
    acc["clean" if not t else "t_runs"] += 4
    acc["identical_use"] += 4 * (split == 0)
    acc["cancelled"] += 4 * (split != 0 and k == 0)
    acc["delayed"] += 4 * (split != 0 and k > split)
    acc["choices"] += 4 * bool(k)
    bad = (4-votes_correct) if k else 0
    acc["wrong"] += bad
    early = 0 < k < t
    acc["early_ok"] += votes_correct if early else 0
    acc["early_wrong"] += bad if early else 0
    acc["missed"] += 4 * bool(t) - (votes_correct if early else 0)
    acc["late"] += 4 * (0 < t <= k)
    acc["clean_called"] += 4 * (not t and k > 0)
    acc["false_stop"] += 4 * (not t and 0 < k < 181) + (bad if early else 0)
    acc["lead"] += votes_correct*(t-k) if early else 0


def check_twin(kind, item, work, other, times):
    tapes = [run_tape(kind, s)[0] for s in (work, other)]
    require(item["first_12"] == [text(tape[:12]) for tape in tapes] and item["T"] == times,
            "illustrative trace")
    width = item["width"]
    for name in ("phase0", "phase1"):
        mark = item[name]
        if mark["at"]:
            start, end = mark["begin"], mark["at"]
            require(mark["amounts"] == [sum(t[start:end]) for t in tapes]
                    and end-start == width and mark["amounts"][0] != mark["amounts"][1],
                    "separation witness")
        else:
            x, y = mark["repeat"]
            require(0 < x < y and (y-x) % len(item["period"]) == (y-x) % width == 0,
                    "periodic positions")
            for s in (work, other):
                def residual(k):
                    tokens = "".join(format(int(w), "03b") for w in s[:k])
                    run = len(tokens) - len(tokens.rstrip(tokens[-1]))
                    return tokens[-1] if kind == "switch" or run % 2 else None
                require(residual(x) == residual(y), "unequal physical memories")


def check_settlements():
    # An independent test by cumulative charges at closed boundaries. No
    # lookup of the first-difference times from the candidate state machine.
    items = json.loads((ROOT / "twins.json").read_text())
    tails = {"".join(p) for size in (1, 2, 3) for p in product(WORDS, repeat=size)
             if size == 1 or len(set(p)) >= 2}
    remaining = set(product(KINDS, MIX, tails))
    require(len(remaining) == 6816, "periodic denominator")
    results = defaultdict(Counter)
    post_crossing_zeros = Counter()
    for row in rows("periods.csv"):
        kind, initial, tail = row["device"], row["initial"], row["period"]
        remaining.remove((kind, initial, tail))
        work = initial + tail*(180//len(tail))
        other = mirror(work)
        a, b = run_tape(kind, work), run_tape(kind, other)
        first_split = first_delta(a[0], b[0])
        times = [next((i for i, u in enumerate(tape[1], 1) if u > 10), 0) for tape in (a, b)]
        require(first_split == int(row["bill_split"]) and first_delta(work, other) == int(row["word_split"])
                and times == [int(row["T0"]), int(row["T1"])], "physical horizon")
        # R was implemented as a cumulative reserve state. Check T against
        # actual new material draws, even after a zero-consumption batch.
        for (draws, cumulative), cutoff in zip((a, b), times, strict=True):
            uses_reserve = [j for j, (n, amount) in enumerate(zip(draws, cumulative, strict=True), 1)
                            if n and amount > 10]
            require(cutoff == (uses_reserve[0] if uses_reserve else 0), "first reserve draw")
            if cutoff and 0 in draws[cutoff:]:
                post_crossing_zeros[kind] += 1
        example = items.get(kind)
        if example and (initial, tail) == (example["initial"], example["period"]):
            check_twin(kind, items.pop(kind), work, other, times)
        different = [j for j in range(1, 182) if a[1][j-1] != b[1][j-1]]
        cache = {}
        for w in range(1, 7):
            for phase in ("p0", "p1", "both"):
                residues = {"p0": {0}, "p1": {1 % w}, "both": {0, 1 % w}}[phase]
                close = next((v for v in different if v % w in residues), 0)
                require(close == int(row[f"w{w}_{phase}"]), (kind, initial, tail, w, phase))
                if w == 2 and phase == "both":
                    require(close == first_split, "two shifted registers")
                if close not in cache:
                    votes_here = [votes(work, f, g, close) for f, g in product(range(2), repeat=2)]
                    cache[close] = {label: [sum(v[i] == owner for v in votes_here) for owner in range(2)]
                                    for i, label in enumerate(("last", "busy", "name"))}
                    cache[close]["state"] = [4, 4] if close else [0, 0]
                for label, amounts in cache[close].items():
                    for r in (0, 1):
                        period_metrics(results[kind, str(w), phase, label], times[r],
                                       amounts[r], close, first_split)
    require(not remaining and not items, "period templates or examples")
    require(post_crossing_zeros == {"switch": 2160}, "reserve-state interpretation")
    check_scores("settlement.csv", "device width phase method", results)


def audit():
    local = check_training()
    check_develop(local)
    print("Independent development reconstruction passed.", flush=True)
    check_transfer(local)
    print("Physical state correspondence, counterfactuals and transfer passed.", flush=True)
    check_settlements()
    print("Cumulative billing, deadlines and repeated histories passed.", flush=True)


if __name__ == "__main__":
    audit()
