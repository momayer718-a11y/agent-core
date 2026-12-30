"""Second implementation of the learning rule and scheduling physics.

The input is a sequence of printable intervals, not the producer's objects.
This file imports no study modules. A "1" means that left is indicated.
"""

from collections import Counter
from functools import lru_cache
from itertools import permutations
from operator import itemgetter


RAW = "5678"
CABLES = tuple("5" + "".join(p) for p in permutations("678"))
BASE = "55555"
STRATEGIES = ("keep", "forever", "last", "same", "triple",
              "narrow", "consensus", "upper")
FILTERS = tuple("".join(k for i, k in enumerate(RAW) if mask >> i & 1)
                for mask in range(16))
ERASE = {s: str.maketrans("", "", "".join(x for x in RAW if x not in s))
         for s in FILTERS}


def require(b, msg):
    if not b:
        raise ValueError(msg)


def needs(wire, jobs):
    # Compare last occurrences rather than stepping a state machine.
    histories = []
    for i, x in enumerate(jobs):
        a, b = wire[:2] if x in wire[:2] else wire[2:]
        histories.append("1" if jobs.rfind(b, 0, i) > jobs.rfind(a, 0, i) else "0")
    return "".join(histories)


@lru_cache(32768)
def keys(prefix):
    return tuple(prefix.translate(ERASE[s])[-1:] for s in FILTERS)


def observations(past, answers, x):
    return [(keys(past[:i]), answers[i]) for i, v in enumerate(past) if v == x]


@lru_cache(16384)
def table(records, today, alphabet):
    matches = []
    for j, keep in enumerate(FILTERS):
        if set(keep) - alphabet:
            continue
        zeros = {z[j] for z, answer in records if answer == "0"}
        ones = {z[j] for z, answer in records if answer == "1"}
        if not zeros.intersection(ones):
            pred = "1" if today[j] in ones else "0" if today[j] in zeros else "?"
            matches.append((keep, pred))
    options = set(map(itemgetter(1), matches))
    shortest = min((len(s) for s, _ in matches), default=0)
    mini = {a for s, a in matches if len(s) == shortest}
    if not records:
        mark = "N"
    elif not options:
        mark = "X"
    elif "0" in options and "1" in options:
        mark = "D"
    elif options == {"?"}:
        mark = "U"
    else:
        mark = "P" if "?" in options else "A"
    return (mark, "1" if options == {"1"} else "0",
            "1" if mini == {"1"} else "0", tuple(matches))


def response(past, answers, x, edits=False):
    """Explicitly delete letters rejected by each candidate before lookup."""
    entries = observations(past, answers, x)
    now = keys(past)
    alphabet = frozenset(past)
    state, decision, narrow, matches = table(frozenset(entries), now, alphabet)
    last = past.rfind(x)
    triple = past.rfind(past[-2:] + x)
    predictions = ("0", str(int("1" in answers)), answers[-1],
                   answers[last] if last >= 0 else "0",
                   answers[triple+2] if triple >= 0 else "0",
                   narrow, decision)
    drop = swap = "-"
    if entries and edits:
        new = entries.pop()
        drop = table(frozenset(entries), now, alphabet)[1]
        for i in range(len(entries) - 1, -1, -1):
            if new[1] != entries[i][1]:
                entries[i] = entries[i][0], new[1]
                entries.append((new[0], "0" if new[1] == "1" else "1"))
                swap = table(frozenset(entries), now, alphabet)[1]
                break
    return predictions, state, drop, swap, matches


def job(time, need, left, available):
    """Sort individual arrivals at the downstream machine by absolute time."""
    simultaneous = need != left
    u = 4 if simultaneous else 1
    v = 3 if simultaneous else 1
    due = sorted(((time + v, 0, "B"), (time + u, 1, "A"), (time + 2, 2, "C")))
    cost = {}
    for release, priority, name in due:
        available = max(available, release) + 2
        cost[name] = available - time - 2 * (name == "C")
    return (u, v, cost["A"], cost["B"], cost["C"]), available


def line(gaps, wanted, choices, initial=0):
    at, available = 0, initial
    bills = []
    for g, need, left in zip(gaps, wanted, choices, strict=True):
        at += int(g)
        cost, available = job(at, need, left, available)
        bills.append(cost)
    return bills, available


@lru_cache(None)
def step(backlog, clash):
    cost, finish = job(0, clash, False, backlog)
    return cost, finish


def fast(gaps, wanted, choices, initial):
    available = initial
    result = []
    for g, need, left in zip(gaps, wanted, choices, strict=True):
        cost, available = step(available - g, need != left)
        result.append(cost)
    return result, sum(gaps) + available


def verify_spend(histogram, expected):
    for i, name in enumerate(("local_A", "local_B", "A", "B", "C")):
        c = Counter()
        for (old, curr), times in histogram.items():
            x, y = old[i], curr[i]
            c["total"] += y * times
            c["items"] += times
            c["max"] = max(c["max"], y)
            c["delta"] += (y - x) * times
            c["over6"] += (y > 6) * times
            c["slower"] += (y > x) * times
            c["faster"] += (y < x) * times
            c["equal"] += (y == x) * times
        require({k: c[k] for k in expected[name]} == expected[name], "account " + name)


class Audit:
    """Independent event-time simulation for all methods and single replays."""
    def __init__(self):
        self.runs = 0
        self.method = {k: Counter() for k in STRATEGIES}
        self.phases = {s: Counter() for s in
                       ("old", "use", "first_need", "wrong_use", "miss_again")}
        self.finish = {s: Counter() for s in STRATEGIES}
        self.diff = Counter()

    def one(self, gaps, need, decisions, initial, check_uses=True):
        self.runs += 1
        calculated = {}
        for label, policy in zip(STRATEGIES, decisions, strict=True):
            if policy not in calculated:
                calculated[policy] = fast(gaps, need, policy, initial)
            costs, end = calculated[policy]
            if label == "keep":
                base = costs
            self.method[label].update(zip(base, costs))
            self.finish[label][end] += 1
        chosen = decisions[-2]
        actual, _ = calculated[chosen]
        first = need.find("1")
        for i, (x, y) in enumerate(zip(need, chosen)):
            phase = ("first_need" if i == first else
                     {("1", "1"): "use", ("0", "1"): "wrong_use",
                      ("1", "0"): "miss_again", ("0", "0"): "old"}[x, y])
            self.phases[phase][base[i], actual[i]] += 1
            if check_uses and x == y == "1":
                reverted = chosen[:i] + "0" + chosen[i+1:]
                control, _ = fast(gaps, need, reverted, initial)
                local = tuple(a - b for a, b in zip(actual[i], control[i]))
                later = [tuple(a-b for a, b in zip(v, u))
                         for v, u in zip(actual[i+1:], control[i+1:])]
                changed = later.count((0, 0, -1, -1, -1))
                require(later == [(0, 0, -1, -1, -1)] * changed +
                        [(0, 0, 0, 0, 0)] * (len(later)-changed), "downstream spill")
                self.diff[local, changed] += 1

    def compare(self, expected):
        require(self.runs == expected["worlds"], "physical denominator")
        for key in STRATEGIES:
            verify_spend(self.method[key], expected["vs_keep"][key])
            f = self.finish[key]
            require(expected["drain"][key] == dict(
                earliest=min(f), latest=max(f), total=sum(i*v for i, v in f.items())),
                    "time to drain")
        for key, value in self.phases.items():
            verify_spend(value, expected["phase"][key])
        check = Counter()
        for entry in expected["single"]:
            v = tuple(entry[k] for k in ("local_A", "local_B", "A", "B", "C"))
            n = entry["later_triples"]
            check[v, n] += entry["cases"]
            require(n == -entry["later_each_person"], "continuation")
        require(self.diff == check, "one-job replay")
