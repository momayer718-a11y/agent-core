"""Independent audit via a unit-service tick calendar and incremental decisions.

The checker has no import from the controllers, stream generators, ledger or
engineering module. Only the frozen tables flow from those implementations.
"""

from collections import Counter, defaultdict
from csv import DictReader, writer
from functools import lru_cache
from io import StringIO
import json
from pathlib import Path


def read(name):
    with Path(name+".csv").open(encoding="ascii", newline="") as f:
        return list(DictReader(f))


def sheet(names, content):
    stream = StringIO()
    out = writer(stream, lineterminator="\n")
    out.writerow(names.split())
    out.writerows(content)
    return stream.getvalue()


def menu(pars, length):
    choices = [(0, -1, "0"*length)]
    for p in pars:
        for delay in range(p):
            digits = ["0"]*length
            for j in range(delay, length, p):
                digits[j] = "1"
            choices.append((p, delay, "".join(digits)))
    return choices


def schedules(stage):
    params = {"dev": ([2, 3, 4], 8), "test": ([5, 7, 10, 11], 23)}
    options = menu(*params[stage])
    jobs = read(stage+"_days")
    assert len(jobs) == 2*len(options)**2
    mirror = {}
    for c, r in enumerate(jobs):
        left, right = divmod(c//2, len(options))
        for side, n in (("A", left), ("B", right)):
            s = side.lower()
            assert (int(r["p"+s]), int(r["f"+s]), r[side]) == options[n]
        assert (int(r["case"]), int(r["lead"])) == (c, c % 2)
        mirror[c] = (right*len(options)+left)*2+1-int(r["lead"])
    return jobs, mirror


def ordered(row):
    if row["lead"] == "0":
        return row["B"], row["A"]
    return row["A"], row["B"]


def classify(row):
    a, b = ordered(row)
    if "1" not in a:
        return "no_advance"
    if "1" not in b:
        return "solo"
    aw = [j for j, v in enumerate(a) if v == "1"]
    bp = [j for j, v in enumerate(b) if v == "1"]
    # Both period lengths occur at least twice in the predefined windows.
    if (aw[1]-aw[0]) % (bp[1]-bp[0]):
        return "nonmultiple"
    return "covered" if set(aw) <= set(bp) else "offset"


@lru_cache(maxsize=32768)
def decode(word):
    cells = []
    for v in word:
        n = int(v, 36)
        assert 0 <= n <= 31
        cells.append((n >> 4, ((n >> 2) & 3)+1, (n & 3)+1))
    return tuple(cells)


@lru_cache(maxsize=256)
def calendar(w, p, wait, linked):
    """Check one isolated pair, peer first at ties, independent of the actor."""
    sent = (w+wait, p)
    done = [None, None]
    scheduled = set()
    paused = 0
    for t in range(-1, 9):
        ports = [0, int(not linked)]
        if linked and sent == (t, t):
            paused = 2
        if paused:
            paused -= 1
            continue
        pending = sorted((sent[i], -i) for i in (0, 1)
                         if sent[i] <= t and done[i] is None)
        for start, key in pending:
            i = -key
            cell = ports[i], t
            if cell not in scheduled:
                scheduled.add(cell)
                done[i] = t+1
    assert len(scheduled) == 2 and all(value is not None and value < 9 for value in done)
    return tuple(d-s for d, s in zip(done, sent, strict=True))


class Person:
    """Stream version of the rule. Only local arrivals and returns update it."""

    def __init__(self, limit, loose=False):
        self.limit = limit
        self.loose = loose
        self.index = 0
        self.normal = None
        self.waiter = False
        self.credits = 0
        self.on_time = None

    def decision(self, now):
        if self.index == 1:
            self.on_time = now
        if self.index == 2:
            self.step = now-self.on_time
        if self.index >= 2:
            self.on_time += self.step
        self.advanced = self.index >= 2 and now+1 == self.on_time
        return int(self.waiter and (self.limit is None or self.credits < self.limit))

    def receive(self, chosen, duration):
        if self.index == 0:
            self.normal = duration
        elif self.index == 1:
            self.waiter = duration > self.normal*3
        elif duration is not None:
            if duration > self.normal:
                self.credits = 0
            elif chosen and duration == self.normal and (self.loose or self.advanced):
                self.credits += 1
        self.index += 1


def replay(wa, pa, links, word, method, replacement=None, offset=0):
    # The independent path labels W and P by the initial tie, not by their names.
    threshold = {"keep": None, "drop": None, "plain": None, "two": 2,
                 "hide2": 2, "swap2": 2}.get(method, 1)
    people = [Person(threshold, method == "loose") for _ in range(2)]
    if method == "plain":
        wa = pa = "0"*len(wa)
    target = 5+wa.index("1") if "1" in wa else -1
    for i, (linked, (t, d, e)) in enumerate(zip(links, decode(word), strict=True)):
        w = 2 if i == 0 else 0 if i < 5 else -int(wa[i-5])
        p = 0 if i < 5 else -int(pa[i-5])
        # Use separate clock origins even on runs with a physical tie.
        action = [people[0].decision(offset+i*10+w), people[1].decision(1001+i*10+p)]
        if method == "direct" or (method == "drop" and i >= 5):
            action = [0, 0]
        assert action == [t, 0] and (d, e) == calendar(w, p, t, linked)
        if i >= 5:
            assert people[0].advanced == (wa[i-5] == "1")
            assert people[1].advanced == (pa[i-5] == "1")
        changed = method.startswith(("swap", "hide")) and i == target
        people[0].receive(t, replacement if changed else d)
        people[1].receive(0, e)
    assert people[0].waiter and not people[1].waiter


@lru_cache(maxsize=32768)
def price(base, word):
    after, before = decode(word), decode(base)
    def spans(rows):
        return [[t+w for t, w, _ in rows], [p for _, _, p in rows]]
    data = Counter(runs=1, service=2*len(word), wait=sum(item[0] for item in after))
    slow, fast = 0, 0
    for label, left, right in zip("WP", spans(before), spans(after), strict=True):
        data["base"+label] = sum(left)
        data["total"+label] = sum(right)
        data["worst"+label] = max(right)
        data["late"+label] = len([x for x in right if x >= 3])
        bad = (sum(left) < sum(right) or max(left) < max(right)
               or data["late"+label] > len([x for x in left if x >= 3]))
        data["hurt"+label] = int(bad)
        data["better"+label] = int(not bad and sum(right) < sum(left))
        for price0, price1 in zip(left, right, strict=True):
            delta = price0-price1
            data["net"] += delta
            if delta:
                data[("fast" if delta > 0 else "slow")+label] += 1
                data["saved" if delta > 0 else "lost"] += abs(delta)
        slow += data["slow"+label]
        fast += data["fast"+label]
    a, b = data["betterW"], data["betterP"]
    harm = max(data["hurtW"], data["hurtP"])
    data.update(both=a*b, onlyW=a*(1-b), onlyP=b*(1-a),
                betterW_sameP=a*int(data["fastP"]+data["slowP"] == 0),
                cleanW=a*int(not slow), cleanBoth=a*b*int(not slow),
                harmed=harm, slower=int(slow > 0), flat=int(slow+fast == 0),
                net_up=int(data["net"] > 0), net_hurt=harm*int(data["net"] > 0),
                transfer=int(not data["net"] and data["baseW"] != data["totalW"]),
                queue=sum(w+p-2 for _, w, p in after))
    return data


def verify_table(name, labels, expected):
    seen = set()
    for row in read(name):
        index = tuple(row.pop(z) for z in labels.split())
        assert index in expected and index not in seen, index
        seen.add(index)
        got = Counter({k: int(v) for k, v in row.items()})
        target = expected[index]
        assert got == target, (name, index, got-target, target-got)
    assert seen == expected.keys()


def initial(xs):
    return next(iter(xs), -1)


def check_forks(c, raw, peer, wire, method, k):
    cells = decode(raw[method])
    other = decode(peer[method])
    a, b = ordered(c)
    n = len(cells)
    early = initial(i for i in range(5, n) if a[i-5] == "1")
    exits = [i for i in range(3, n) if not cells[i][0] and cells[i-1][0]]
    resume = [i for i in range(3, n) if cells[i][0] and not cells[i-1][0]]
    jams = [i for i in range(5, n) if cells[i] == (0, 4, 3)]
    at = initial(exits)
    h, swap = "hide"+k, "swap"+k
    def differs(text, p):
        return initial(i for i in range(n) if cells[i][p] != text[i][p])
    receipt = differs(other, 1)
    visible = receipt+1 if 0 <= receipt < n-1 else -1
    fork = differs(other, 0)
    hidden, swapped = differs(decode(raw[h]), 0), differs(decode(raw[swap]), 0)
    def view(word, j):
        x = decode(word)
        dates = [2, 10, 20, 30, 40]+[50+10*i-int(v) for i, v in enumerate(a)]
        return tuple((dates[i]-dates[j], x[i][0], x[i][1]) for i in range(j))
    if fork >= 0:
        assert view(raw[method], fork) != view(peer[method], fork)
    same = at >= 5 and view(raw[method], at) == view(peer[method], at)
    opposite = same and calendar(-int(a[at-5]), -int(b[at-5]), 0, True)[0] == 4
    if opposite:
        assert calendar(-int(a[at-5]), -int(b[at-5]), 1, True) == (1, 1)
        assert calendar(-int(a[at-5]), -int(b[at-5]), 0, False) == (1, 1)
    values = dict(early=early, first_return=receipt, first_visible=visible, first_choice=fork,
                  stop=at, resume=initial(resume), stop_count=len(exits), resume_count=len(resume),
                  jam=initial(jams), hidden=hidden, swapped=swapped, opposite=opposite)
    for name, number in values.items():
        assert int(raw[name+k]) == number, (c, name)
    return Counter(runs=1, no_early=early < 0, early_last=early == n-1,
                   changed_return=receipt >= 0, masked_return=early >= 0 and receipt < 0,
                   visible=visible >= 0, changed_action=fork >= 0, stopped=bool(exits),
                   no_stop=not exits, exits=len(exits), on_shared=at >= 0 and wire == "shared",
                   late_only=receipt == n-1, resumed=bool(resume), entries=len(resume),
                   jam_after=bool(jams), jam_immediate=at >= 0 and at in jams,
                   early_success_at_end=a[-1] == "1" and cells[-1] == (1, 1, 1),
                   hidden_changed=hidden >= 0, swapped_changed=swapped >= 0,
                   hide_cost_change=not price(raw[method], raw[h])["flat"],
                   swap_cost_change=not price(raw[method], raw[swap])["flat"], opposite_now=opposite)


def run(stage):
    jobs, mirror = schedules(stage)
    files = {name: read(stage+"_"+name) for name in ("shared", "split")}
    assert all(len(v) == len(jobs) for v in files.values())
    methods = "keep direct drop loose one two hide1 hide2 swap1 swap2 plain".split()
    scores, forks = defaultdict(Counter), defaultdict(Counter)
    repeats = []
    for wire in files:
        other = "shared" if wire == "split" else "split"
        checked = 0
        for i, (c, raw) in enumerate(zip(jobs, files[wire], strict=True)):
            w, p = ordered(c)
            paired = files[other][i]
            assert int(raw["case"]) == i and raw["group"] == classify(c)
            assert {k: v for k, v in raw.items() if k != "case"} == {
                k: v for k, v in files[wire][mirror[i]].items() if k != "case"}
            linked = [True]*5+[wire == "shared"]*len(w)
            for m in methods:
                replace = None
                if m.startswith("swap") and "1" in w:
                    replace = decode(paired["keep"])[5+w.index("1")][1]
                replay(w, p, linked, raw[m], m, replace, offset=500+i)
                checked += 1
                vs = ["keep"]
                if m == "keep":
                    vs.append("plain")
                if m.startswith(("hide", "swap")):
                    vs.append("one" if m.endswith("1") else "two")
                for name in vs:
                    for label, j in (("all", 0), ("body", 5)):
                        scores[wire, label, m, name].update(price(raw[name][j:], raw[m][j:]))
            scores[wire, "warm", "keep", "direct"].update(price(raw["direct"][:5], raw["keep"][:5]))
            for k, m in (("1", "one"), ("2", "two")):
                checked_row = check_forks(c, raw, paired, wire, m, k)
                for group in ("all", raw["group"]):
                    forks[wire, m, group].update(checked_row)
        repeats.append((wire, len(jobs), checked, checked*2*len(linked), len(jobs)))
    verify_table(stage+"_scores", "wire scope method against", scores)
    verify_table(stage+"_forks", "wire method group", forks)
    examples = json.loads(Path(stage+"_examples.json").read_bytes())
    for key, example in examples.items():
        idx = example["case"]["case"]
        for name, val in example["case"].items():
            assert str(val) == jobs[idx][name]
        for wire in files:
            assert example["traces"][wire] == {m: files[wire][idx][m] for m in methods}
    return {stage+"_audit.csv": sheet("wire cases traces jobs mirrored", repeats)}
