"""Independent checks of the claims. No imports from any transition program."""
from csv import DictReader
from itertools import groupby
from math import comb
from pathlib import Path
from random import Random


def rows(file):
    with Path(file).open(encoding="utf-8", newline="") as f:
        return list(DictReader(f))


def single_bit():
    # A frozen set is any odd subset of sinks. Compare each vector directly.
    graph = rows("vectors.csv")
    for row in graph:
        n, v, outcome, closed, frozen, most = map(int, row.values())
        direction = f"{v:0{n}b}"
        sinks = sum(a == "0" and b == "1" for a, b in zip(direction, direction[1:]+direction[:1]))
        if sinks == 0:
            assert (outcome, closed, frozen, most) == (1+int(v > 0), 1, 0, 0)
        else:
            assert outcome == 0 and frozen == closed == 2**sinks
            assert most == sinks - (sinks % 2 == 0)
    assert len(graph) == 680
    # For label 232, the rarer symbol needs spacings >= 3.
    for r in rows("labels.csv"):
        if int(r["label"]) != 232:
            continue
        n = int(r["n"])
        count = int(r["include_pure"])
        for k in range(1, n//3 + 1):
            count += (n*comb(n-2*k-1, k-1)) // k
        assert int(r["plus"]) == int(r["minus"]) == count


def aggregate():
    graph = rows("graphs.csv")
    assert sum(int(r["mismatch"]) for r in graph) == 0
    assert sum(int(r["tests"]) for r in graph) == 174080
    paths = rows("paths.csv")
    assert sum(int(r["ticks"]) for r in paths) == 17581928
    assert sum(int(r["complete"]) for r in paths) == 738176
    cases = rows("clocks.csv")
    assert len(cases) == 320 and all(r["cut"] == "0" for r in cases)
    assert sum(int(r["observed"]) for r in cases) == 44356986
    assert sum(int(r["wrong"]) > 0 for r in cases) == 278
    for r in cases:
        n = int(r["n"])
        m = min(r["input"].count("0"), r["input"].count("1"))
        assert max(int(r["first_H"]), int(r["first_M"])) <= int(r["first_reset"])
        assert int(r["certified"]) - int(r["first_reset"]) >= n*(m+2)
    pairs = rows("paired.csv")
    for r in pairs:
        n, m, _, t, shifts, cut, attempts, moves, both, prep, sparse = map(int, r.values())
        assert (shifts, cut) == (4, 0)
        assert moves == attempts*n*(m+2)+4 and both == attempts+4
        assert t == prep+moves and prep >= sparse
    assert len(pairs) == 320
    for r in rows("stretch.csv"):
        n, _, _, cut, length, size, h, m, _ = map(int, r.values())
        assert cut == 0 and length % n == 0 and size == n+2*length
        assert h == 1 and m >= 3 and m % 2 == 1


def partition_checks():
    for row in rows("sectors.csv"):
        n, k, total, passes, mixed, errors = map(int, row.values())
        assert total == 2**(n+1)*comb(n, k)
        expected = n*(2**n-2) if k == 1 else 0
        assert passes == 2*comb(n, k)+expected and mixed == expected and errors == 0
    records = set()
    for row in rows("prepared.csv"):
        d, start, m = (int(row[f]) for f in ("plus", "start", "marks7"))
        x = row["input"]
        assert int(row["matched_moves"]) == 135
        cut = [i for i in range(15) if m >> i & 1]
        assert len(cut) == 7 and (start-d) % 15 in cut
        # Count signs between successive cuts in physical, increasing order.
        sections = [(x+x)[a+1:b+1] for a, b in zip(cut, cut[1:]+[cut[0]+15])]
        assert sorted(map(len, sections)) == [2]*6+[3]
        assert all(s.count(str(1-d)) == 1 for s in sections)
        assert (x, m) not in records
        records.add((x, m))
    assert len(records) == 15*3*2**6*2
    assert len({x for x, _ in records}) == 1920


# Task = (direction sign, conflict, tally string, selector). On this level no
# local register or underlying spin is needed to predict another operation.
PHASES = ("", "-", "+", "-+", "reset", "fresh")


def decode(x, spin, stripe, want, alive, raw):
    n = len(x)
    marks, ports = set(), {}
    for e in range(n):
        j = (e+1) % n
        if stripe[e] == stripe[j]:
            marks.add(e)
        if spin[e] == spin[j]:
            a, b = raw[e], raw[j]
            ports[e] = (1 if (a//36 + b//36) % 2 else -1,
                        (a//18 + b//18) % 2, PHASES[(a//3 + b//3) % 6], (a+b) % 3)
    return Account(x, ports, marks, want, alive)


def alarm(task):
    d, failure, bag, _ = task
    return failure or bag == ("-" if d > 0 else "+")


class Account:
    def __init__(self, x, ports, marks, want, alive):
        self.x = x
        self.n = len(x)
        self.ports, self.marks = ports, marks
        self.want, self.alive = want, alive

    def key(self):
        return (tuple(sorted(self.ports.items())), frozenset(self.marks),
                tuple(self.want), tuple(self.alive))

    def choose(self, j):
        n = self.n
        incident = self.ports.keys() & {(j-1) % n, j}
        if not incident:
            return "idle"
        if len(incident) == 2:
            for i in incident:
                del self.ports[i]
            return "pair"
        edge = incident.pop()
        arc = self.ports[edge]
        d, _, bag, knob = arc
        error = edge in self.marks and alarm(arc)
        if (edge + (d > 0)) % n != j:
            if not error:
                return "idle"
            self.ports[edge] = (*arc[:3], (knob+1) % 3)
            return "prepare"
        del self.ports[edge]
        dest = (edge+d) % n
        if error and knob != 1:
            self.marks.symmetric_difference_update({edge, dest})
            self.ports[dest] = (d if knob == 0 else -d, 1, "", 0)
            return "push" if knob == 0 else "reverse"
        event = "inside"
        if error:
            bag, event = "fresh", "restart"
        elif edge in self.marks:
            if bag in ("-", "+", ""):
                bag, event = "reset", "reset"
            else:
                bag, event = "", "count"
        reset = bag in ("reset", "fresh")
        symbol = "+" if self.x[j] else "-"
        if reset:
            self.alive[j] = 1
        elif self.alive[j] and symbol not in bag:
            bag = symbol if not bag else "-+"
            self.alive[j] = 0
        conflict = 0
        if dest in self.marks:
            conflict = int(bag != "fresh" and reset != self.want[j])
            self.want[j] = int(bag in ("-", "+", ""))
        self.ports[dest] = d, conflict, bag, 0
        return event


def read_probe(row):
    x = [int(v) for v in "011"+"01"*6]
    return decode(x, *[list(map(int, row[k])) for k in ("s", "t", "w", "l")],
                  list(map(int, row["registers"].split("."))))


def intervention():
    trace = rows("intervene.csv")
    groups = {}
    for label, block in groupby(trace, lambda r: (r["initial_k"], r["edit"])):
        data = list(block)
        account = read_probe(data[0])
        for r in data[1:]:
            name = account.choose(int(r["site"]))
            assert name == r["action"] and account.key() == read_probe(r).key()
        groups[label] = [int(r["H"]) for r in data]
    assert groups["1", "0"] == groups["7", "0"] == groups["1", "1"]
    assert groups["7", "1"][:-1] == groups["1", "0"][:-1]
    assert groups["7", "1"][-1] == 2 and groups["1", "1"][-1] == 3


def initialize(n, a, r):
    rng = Random(71000000+100000*n+100*a+r)
    if a == 3:
        x = [rng.randrange(2) for _ in range(n)]
    elif a == 1:
        x = [i % 2 for i in range(n)]
    else:
        x = [int(i >= n//2) for i in range(n)]
    if a in (0, 2):
        edges = set(range(n)) if a == 0 else {0}
        return Account(x, {i: (-1, 0, "", 0) for i in edges}, edges, [0]*n, [0]*n)
    raw = [rng.randrange(1152) for _ in range(n)]
    return decode(x, *[[(v//unit) % 2 for v in raw] for unit in (576, 288, 144, 72)],
                  [v % 72 for v in raw])


def replay(row):
    n, a, r = [int(row[k]) for k in ("n", "group", "run")]
    env = initialize(n, a, r)
    assert row["input"] == "".join(map(str, env.x))
    random = Random(92000000+100000*n+100*a+r)
    good = 1 if 2*sum(env.x) > n else -1
    idle = prep = pair = steps = solo = bad = repairs = solo_repairs = 0
    records = {}
    first = None
    for t in range(120*n*n+1):
        one = len(env.ports) == 1
        if one:
            first = t if first is None else first
            (e, arc), = env.ports.items()
            if e in env.marks and alarm(arc):
                records.clear()
            else:
                key = env.key()
                earlier, index, mistakes = records.setdefault(key, (steps, t, bad))
                if earlier != steps:
                    assert mistakes == bad
                    period = steps-earlier
                    break
        points = sorted(set(env.ports) | {(i+1) % n for i in env.ports})
        result = env.choose(random.choice(points))
        if result == "pair":
            pair += 1
        elif result == "idle":
            idle += 1
        elif result == "prepare":
            prep += 1
        else:
            steps += 1
            recovery = result in ("restart", "reverse", "push")
            repairs += recovery
            if one:
                solo += 1
                bad += arc[0] != good
                solo_repairs += recovery
    else:
        raise AssertionError("missing quiet cycle")
    assert len(env.marks) == 1 and period == n*(2+min(sum(env.x), n-sum(env.x)))
    fields = ("first_H cut choices idle prepares pairs moves solo wrong repairs "
              "solo_repairs period start_cycle end_H end_M at_edge")
    target = [int(row[field]) for field in fields.split()]
    assert target == [first, 0, t, idle, prep, pair, steps, solo, bad, repairs,
                      solo_repairs, period, index, 1, 1, e], (n, a, r)


def run():
    single_bit()
    aggregate()
    partition_checks()
    intervention()
    results = rows("solo_sample.csv")
    assert len(results) == 384
    for row in results:
        replay(row)
    assert sum(int(r["wrong"]) > 0 for r in results) == 365
    assert sum(int(r["choices"]) for r in results) == 651699
    return len(results)


if __name__ == "__main__":
    print("independent replays", run())
