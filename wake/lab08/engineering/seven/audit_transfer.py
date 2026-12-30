"""Independent route expansion and replay by pairs of disjoint subsets."""

from functools import cache
from itertools import permutations, product

from crosscheck import audit, check, same


PAIRS = frozenset((a, b) for a in range(1, 16) for b in range(1, 16) if not a & b)
NAMES = "sum keep now forever current rank exact oracle".split()
ORDER = sorted(permutations((0, 1, 2, 3)))


def wiring():
    return ["01", "02", "03", "12", "13", "23"]


def arrange(wire, xs, period):
    route = set(map(int, wire))
    out = []
    for j, x in enumerate(xs):
        departure = period * j + 16
        offset = (6, 6, 6)[j] if j < 3 else 0
        shared = sum(x[k] for k in route)
        rest = sum(x[k] for k in {0, 1, 2, 3} - route)
        out.append((departure - offset, departure, departure - offset + shared,
                    departure + max(shared, rest), *x))
    return tuple(out)


def listings(held):
    histories = [0, 8, 24, -8, -24] if held else [0, 6, 24]
    x = (2, 4, 10, 18) if held else (2, 4, 6, 12)
    speeds = [(201, (5, 7, 13, 21), (5, 13, 15, 21)),
              (257, (7, 13, 31, 55), (7, 31, 37, 55))] if held else [(144, x, (2, 8, 10, 12))]
    for wire, first, prefix, tempo, order in product(wiring(), (0, 1), histories,
                                                     range(len(speeds)), ORDER):
        step, a, b = speeds[tempo]
        middle = sorted(permutations(x), reverse=prefix < 0)[:abs(prefix)]
        tail = [tuple(s[j] for j in order) for s in (a, b, a, b, a)]
        values = [(10, 10, 10, 10)] * 12 + middle + tail
        meta = dict(wire=wire, first=first, prefix=prefix, tempo=tempo, order="".join(map(str, order)))
        yield meta, arrange(wire, values, step)


@cache
def totals(x):
    return tuple(sum(s for j, s in enumerate(x) if k & (1 << j)) for k in range(16))


@cache
def choices(x):
    parts = totals(x)
    return frozenset((a, b) for a, b in PAIRS if parts[a] > parts[b])


def rerun(history, v):
    remaining = PAIRS
    for choices_then, quick in history:
        remaining = remaining & choices_then if quick else remaining - choices_then
    return decide(remaining, v, history)


def decide(remaining, v, history):
    if len({y for _, y in history}) < 2:
        return "one"
    if not remaining:
        return "none"
    if remaining <= v:
        return "free"
    return "slow" if remaining.isdisjoint(v) else "split"


def flags(history, v, live, answer):
    def vote(records):
        return int(rerun(records, v) != "free")
    removal = 0
    for index in range(len(history)):
        if vote(history[:index] + history[index + 1:]) != answer:
            removal += 2**index
    swap = ""
    if len({y for _, y in history}) == 2:
        changes = list(history)
        j = next(j for j, (_, q) in enumerate(changes) if q != changes[0][1])
        for k in (0, j):
            changes[k] = changes[k][0], not changes[k][1]
        swap = vote(changes)
    shifted = vote([(a, history[j - 1][1]) for j, (a, _) in enumerate(history)])
    return dict(records=len(history), quick=sum(q for _, q in history), live=len(live),
                yes=len(live & v), reason=rerun(history, v), wait=answer, empty=vote([]),
                flips=f"{removal:x}", swap=swap, shift=shifted)


def verify_choice(i, meta, name, actual, wanted, edits):
    history = []
    live = PAIRS
    shared = sum(1 << int(c) for c in meta["wire"])
    truth = (15 - shared, shared)
    shortest = None
    active = frozen = False
    records = []
    for j, (x, w, d) in enumerate(actual):
        observed = tuple(sorted(x).index(r) + 1 for r in x) if name == "rank" else x
        v = choices(observed)
        if not active or name == "now":
            answer = 0
        elif name == "oracle":
            answer = wanted[j]
        elif name == "keep":
            answer = 1
        elif name == "current":
            answer = int((3, 12) not in v)
        elif name == "exact":
            prior = {k for _, k in records}
            at_x = {k for m, k in records if m == x}
            answer = int(len(prior) < 2 or at_x != {True})
        else:
            ok = decide(live, v, history) == "free"
            frozen = frozen or (name == "forever" and ok)
            answer = int(not (ok or frozen))
        check(w == answer, ("decision", i, j, name))
        if name == "sum":
            check(truth in live, "physical comparison lost")
            if j >= len(actual) - 5:
                expected = flags(history, v, live, answer)
                same(next(edits), dict(id=i, pos=j - len(actual) + 5, **expected), "alteration")
        if w:
            fast = d == shortest
            live = live & v if fast else live - v
            history.append((v, fast))
            records.append((x, fast))
        elif shortest is not None and d - shortest >= 2:
            active = True
        shortest = min(shortest, d) if shortest is not None else d
    if name == "sum":
        check(truth in live, "lost true relation after last observation")


def review(data, held=False):
    return audit(data, "turn" if held else "pilot", listings(held), NAMES, verify_choice)
