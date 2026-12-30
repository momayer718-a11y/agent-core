"""Independent expiry check by direct history scans and feasible cutoffs."""

from collections import Counter, defaultdict
import csv
from functools import lru_cache
from io import StringIO
from itertools import product
import json
from pathlib import Path
import sys

from cover_audit import ring
from review import (BASE, CABLES, RAW, fast, keys, line, require,
                    response, table, verify_spend)


POLICIES = ("base", "locked", "point", "inner", "outer")
ALL = ("keep", *POLICIES, "upper")


def raw_grid(arm):
    if arm == "dev":
        return ("up",), [4, 8, 12, 16, 20], 24, [12, 16, 20]
    if arm == "test":
        return ("down", "back"), [6, 12, 18, 24, 30], 36, [13, 19, 25, 31]
    raise ValueError("arm")


def schedule(style, wire, config, sizes, longest):
    group, query, shift, order = map(int, config)
    a, b, d, e = wire if not group else wire[2:] + wire[:2]
    span = [longest, 1, longest] + sorted(sizes, reverse=bool(order))
    span += sizes + [longest, 1]
    source = ring(3, style)
    sections = [a+b+((d+e)*(longest+1))[shift:k+shift]+(a+b)[query] for k in span]
    word = source + "".join(sections)
    points = [66 + sum(len(w) for w in sections[:i]) - 1 for i in range(1, 16)]
    return word, points, span


def marks(wire, word, mode, first):
    """Use the most recent relevant letter, without a live vane simulation."""
    spent, resets, out = set(), [], []
    threshold = first if mode == "once" else int(mode[3:]) if mode != "stay" else None
    for i, x in enumerate(word):
        pair = wire[:2] if x in wire[:2] else wire[2:]
        lo, hi = [word.rfind(y, 0, i) for y in pair]
        j = max(lo, hi)
        fault = (threshold is not None and j >= 0 and i-j > threshold and
                 (mode != "once" or pair not in spent))
        if fault:
            spent.add(pair)
            resets.append(str(i-len(BASE)+1))
        out.append("1" if not fault and hi > lo else "0")
    return "".join(out[len(BASE):]), ".".join(resets) or "-"


def coord(word, i, symbols):
    j = max(word.rfind(y, 0, i) for y in symbols)
    return (word[i], word[j] if j >= 0 else ""), i-j-1


@lru_cache(None)
def train(history, ob):
    decisions = []
    for i in range(len(BASE), len(history)):
        predictions, state, *_ = response(history[:i], ob[:i], history[i])
        require(state != "X", "no explanation in training")
        decisions.append(predictions[-1])
    groups = {}
    for x in RAW:
        tests = response(history, ob, x)[-1]
        require(len(tests) == 1, "not fully identified")
        groups[x] = tests[0][0]
    return "".join(decisions), groups


class Evidence:
    """Enumerate all consistent monotone threshold hypotheses as bits.

    Bit j denotes the rule 'depart precisely when the number skipped is
    less than j'. The last bit covers all cutoffs beyond the observation.
    """
    def __init__(self, size):
        self.constants = {}
        self.rejected = set()
        self.curves = defaultdict(lambda: (1 << (size+2))-1)
        self.latest = {}
        self.ages = defaultdict(lambda: ([], []))

    def update(self, key, age, value):
        old = self.constants.setdefault(key, value)
        if old != value:
            self.rejected.add(key[0])
        old_votes = (1 << (age+1))-1
        self.curves[key] &= ~old_votes if value == "1" else old_votes
        self.latest[key, age] = value
        self.ages[key][int(value)].append(age)

    def read(self, key, age):
        book = self.constants[key]
        if key[0] not in self.rejected:
            return book*5, "A", ["-"]*4
        point = self.latest.get((key, age), "0")
        live = self.curves[key]
        check = (1 << (age+1))-1
        zero, one = self.ages[key]
        inner = str(int(not (live & check))) if live else point
        outer = str(int(bool(live >> (age+1)) and bool(one))) if live else point
        info = [str(age), str(max(one, default=-1)), str(min(zero, default="inf")),
                str(int(not live))]
        return "0" + book + point + inner + outer, "X", info


def reconstruct(raw, need, ends, bounds):
    # Fully identified training books can only lose candidates after training.
    word = BASE + raw
    answers = "0"*5 + need
    first, groups = train(word[:71], answers[:71])
    register = Evidence(len(word))
    empty, invalid, actions = [], [], []
    for i in range(71):
        xy, age = coord(word, i, groups[word[i]])
        register.update(xy, age, answers[i])
    require(not register.rejected, "prior contradiction")
    for i in range(71, len(word)):
        j = i - 5
        xy, age = coord(word, i, groups[word[i]])
        calls, state, info = register.read(xy, age)
        if j in ends:
            want = bounds[ends.index(j)]
            require([want[k] for k in ("need", "moves", "state", "age", "g", "h", "conflict")]
                    == [answers[i], calls, state, *info], ("bound", want))
        if j == ends[1]:
            before = frozenset((keys(word[:q]), answers[q]) for q in range(i)
                               if word[q] == word[i] and q != ends[0]+5)
            erased = table(before, keys(word[:i]), frozenset(word[:i]))[1]
        empty.append(str(int(state == "X")))
        invalid.append(str(int(info[3] == "1")))
        actions.append(calls)
        register.update(xy, age, answers[i])
    estimates = {name: first+"".join(calls[t] for calls in actions)
                 for t, name in enumerate(POLICIES)}
    estimates.update(keep="0"*len(raw), upper=need)
    return estimates, erased, "0"*66+"".join(empty), "0"*66+"".join(invalid)


def check_scores(acc, moves, needed, ends):
    bad = {i for i, (a, w) in enumerate(zip(moves, needed, strict=True)) if a != w}
    acc.update(dict(worlds=1, items=len(moves), needs=needed.count("1"),
                    no_need="1" not in needed, perfect=not bad,
                    miss=sum(moves[i] == "0" for i in bad),
                    wrong=sum(moves[i] == "1" for i in bad)))
    if ends:
        which = {j for j, i in enumerate(ends) if i in bad}
        acc.update(dict(probe_wrong=sum(moves[ends[j]] == "1" for j in which),
                        probe_miss=sum(moves[ends[j]] == "0" for j in which),
                        short_miss=1 in which and needed[ends[1]] == "1",
                        all_probes=not which, last_error=14 in which,
                        opening=len(which & {0, 1, 2}), sweep=len(which & set(range(3, 8))),
                        repeat=len(which & set(range(8, 13))),
                        ending=len(which & {13, 14})))


def buckets():
    return {a: Counter() for a in ALL}


class Ledger:
    def __init__(self):
        self.actions, self.cost, self.end = buckets(), buckets(), buckets()
        self.tail = line(BASE, "00000", "10000")[1]-25

    def add(self, gaps, need, paths, ends):
        steps = tuple(map(int, gaps))
        for label in ALL:
            check_scores(self.actions[label], paths[label], need, ends)
            bill, done = fast(steps, need, paths[label], self.tail)
            if label == "keep":
                baseline = bill
            self.cost[label].update(zip(baseline, bill))
            self.end[label][done] += 1

    def check(self, stored):
        for name in ALL:
            require(self.actions[name] == stored["actions"][name], ("tally", name))
            verify_spend(self.cost[name], stored["fees"][name])
            t = self.end[name]
            require(dict(total=sum(t.elements()), earliest=min(t), latest=max(t))
                    == stored["end"][name], ("final drain", name))


def audit(data, arm):
    def read(p):
        return list(csv.DictReader(StringIO(data[f"{p}_{arm}.csv"])))
    table_out = json.loads(data[f"expiry_{arm}.json"])
    strings, rows, points = read("intervals"), read("lifetime"), read("bounds")
    styles, mid, maxlen, lifetimes = raw_grid(arm)
    modes = ["stay", *("ttl"+str(i) for i in lifetimes), "once"]
    n = len(styles)*6*16
    require((len(strings), len(rows), len(points)) ==
            (n, n*len(modes), n*len(modes)*15), "grid")
    cases = {r["id"]: r for r in strings}
    runs = {(r["id"], r["world"]): r for r in rows}
    limits = {(r["id"], r["world"], int(r["episode"])): r for r in points}
    bills = {m: Ledger() for m in modes}
    single = Ledger()
    split = defaultdict(buckets)
    physical, pairs = defaultdict(Counter), defaultdict(Counter)
    for style, wire in product(styles, CABLES):
        prefix = f"{style}-{wire}-"
        training = None
        for bits in product("01", repeat=4):
            config = "".join(bits)
            name = prefix + config
            c = cases[name]
            raw, ends, sizes = schedule(style, wire, config, mid, maxlen)
            require(c["gaps"] == raw and list(map(int, c["lengths"].split("."))) == sizes
                    and list(map(int, c["turns"].split("."))) == [i+1 for i in ends], name)
            paired = {}
            for m in modes:
                case = runs[name, m]
                details = [limits[name, m, j] for j in range(1, 16)]
                need, resets = marks(wire, BASE+raw, m, lifetimes[0])
                require(int(case["need"], 16) == int(need, 2) and
                        resets == case["resets"], ("mechanical", name, m))
                paths, cut, empty, reject = reconstruct(raw, need, ends, details)
                for field, text in (("empty", empty), ("conflict", reject),
                                    *((a, paths[a]) for a in POLICIES)):
                    require(int(case[field], 16) == int(text, 2), ("decision", name, m, field))
                require(case["drop"] == cut, ("erasure", name))
                paired[m] = (need, paths)
                past = (raw[:66], need[:66], {k: v[:66] for k, v in paths.items()})
                if training is None:
                    single.add(*past, ())
                    training = past
                bills[m].add(raw, need, paths, ends)
                direction = "asc" if config[-1] == "0" else "desc"
                for policy, choice in paths.items():
                    check_scores(split[m+"_"+direction][policy], choice[66:], need[66:],
                                 [j-66 for j in ends])
                x, y = ends[:2]
                wrong = paths["base"][y] != need[y]
                physical[m].update(dict(trials=1, training_diff=past != training,
                    no_reset=resets == "-", no_empty="1" not in empty,
                    empty_events=empty.count("1"), empty_last=empty.endswith("1"),
                    conflicting_trials="1" in reject, conflicting_lookups=reject.count("1"),
                    last_conflict=reject.endswith("1"),
                    first_long_wrong=paths["base"][x] != need[x], first_short_wrong=wrong,
                    drop_rescue=wrong and cut == need[y],
                    empty_all_later_x=all(empty[i] == "1" for i in ends[1:])))
            for implicit in modes[1:-1]:
                for a, b, j in (("stay", implicit, 1), (implicit, "once", 3)):
                    one, two = paired[a], paired[b]
                    i = ends[j-1]
                    t = pairs[f"{a}_{b}_{j}"]
                    t["pairs"] += 1
                    for p in ALL[:-1]:
                        # With the same action the local time encodes the response.
                        t[p] += (one[1][p][:i] == two[1][p][:i] and one[0][:i] == two[0][:i]
                                 and one[0][i] != two[0][i])
    single.check(table_out["training"])
    for mode, bill in bills.items():
        bill.check(table_out["full"][mode])
    require(split == table_out["order"], "order counts")
    require(physical == table_out["physical"], "failure counts")
    require(pairs == table_out["paired"], "paired histories")
    return dict(schedules=n, courses=len(rows), probes=len(points),
                pairs=sum(c["pairs"] for c in pairs.values()))


def files(arm):
    return {p: Path(p).read_text(encoding="utf-8") for p in
            (f"intervals_{arm}.csv", f"lifetime_{arm}.csv",
             f"bounds_{arm}.csv", f"expiry_{arm}.json")}


if __name__ == "__main__":
    print(audit(files(sys.argv[1]), sys.argv[1]))
