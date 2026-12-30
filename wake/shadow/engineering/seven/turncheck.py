"""Independent replay of expanding support, mechanical constraints and full costs."""

from collections import Counter, defaultdict
from functools import lru_cache
from itertools import combinations
import json

from ledgercheck import HERE, rows, two_input_tables, ensure, as_tuple, projections


@lru_cache(maxsize=16384)
def infer(facts, rule):
    # Try every subset of the four columns directly. A legal projection
    # never assigns opposite receipts to the same projected value.
    valid = []
    for cols in projections(4):
        low = {x & cols for x, slow in facts if not slow}
        high = {x & cols for x, slow in facts if slow}
        if low.isdisjoint(high):
            valid.append((cols, high))
    least = min(m.bit_count() for m, _ in valid)
    accepted = None
    for mask, slow in valid:
        size = mask.bit_count()
        use = size <= 2 if rule == "B" else size == least if rule == "Z" else size <= max(2, least)
        if use:
            agrees = {x for x in range(16) if x & mask in slow}
            accepted = agrees if accepted is None else accepted & agrees
    return frozenset(accepted or ()), least


def execute(xs, q, who, facts=frozenset(), large=frozenset()):
    separate, first = [], 0
    label = "R" if who == "blind" else who
    suitable, k = infer(facts, label)
    for t, x in enumerate(xs):
        act = int(t not in large and x in suitable)
        separate.append(act)
        if act or (who == "blind" and t in large):
            continue
        if (x, q[t]) not in facts:
            facts = facts.union(((x, q[t]),))
            suitable, k = infer(facts, label)
            if not first and k >= 3:
                first = t+1
    return tuple(separate), k, first


def calendars():
    yield ("none", -1, -1), frozenset()
    for j in range(16):
        yield ("single", j, -1), frozenset((j,))
    for step in range(4):
        for start in range(4):
            current = start
            large = set()
            for week in range(4):
                large.update(16*week+current+4*r for r in range(4))
                current = (current+step) % 4
            yield ("rotate", start, step), large


# Complete physical bills in order (belt stopped, use platform).
BILLS = {(0, 0): (3, 3, 5), (1, 0): (6, 6, 8), (0, 1): (4, 5, 7), (1, 1): (4, 3, 6)}


def contrast(q, acts, old):
    cells = Counter(zip(q, acts, old, strict=True))
    data = [(BILLS[v, t], BILLS[v, r], count) for (v, t, r), count in cells.items()]
    faster = sum(c for now, before, c in data if now[0] < before[0])
    slower = sum(c for now, before, c in data if now[0] > before[0])
    out = dict(cases=1, changed=slower+faster, changed_cases=int(bool(slower+faster)),
               clean=int(not slower), faster=faster, slower=slower)
    joint = True
    bad = False
    for k, due in enumerate((4, 4, 6)):
        loss = sum(max(0, a[k]-b[k])*c for a, b, c in data)
        gross = sum(max(0, b[k]-a[k])*c for a, b, c in data)
        peak = max(a[k] for a, _, _ in data)-max(b[k] for _, b, _ in data)
        late = sum(((a[k] > due)-(b[k] > due))*c for a, b, c in data)
        joint &= gross > loss and peak <= 0 and late <= 0
        bad |= gross < loss or peak > 0 or late > 0
        for key, val in (("loss", loss), ("gross", gross), ("saving", gross-loss),
                         ("peak", peak), ("late", late)):
            out[key+str(k)] = val
    out.update(joint=int(joint), worse=int(bad), safe_joint=int(joint and not slower))
    return out


def inspect(q, run, large):
    a, degree, noticed = run
    n = len(a)
    wrong = [i for i, v in enumerate(a) if v > q[i]]
    skip = [i for i, v in enumerate(a) if v < q[i]]
    ensure(not any(a[i] for i in large), "oversized job went to platform")
    data = contrast(q, a, (0,)*n)
    data.update(jobs=n, hit=sum(a)-len(wrong), wrong=len(wrong), missed=len(skip),
                compulsory=len(large), locked_miss=sum(q[j] for j in large),
                wrong_cases=int(bool(wrong)), end_wrong=sum(i >= n-16 for i in wrong),
                end_missed=sum(i >= n-16 for i in skip), perfect=int(q[-16:] == a[-16:]),
                noticed=int(bool(noticed)), after_wrong=sum(i >= noticed > 0 for i in wrong),
                after_miss=sum(i >= noticed > 0 and i not in large for i in skip))
    data["degree"+str(degree)] = 1
    return data


def check_trace(row, label, actual):
    text, degree, seen = row[label].split(".")
    expected, k, first = actual
    action = int(text, 16)
    ensure(0 <= action < (1 << len(expected)) and as_tuple(action, len(expected)) == expected
           and (int(degree), int(seen)) == (k, first),
           ("trajectory", row["wire"], row["offset"], row["stride"], label))


def fixed_cover(width, errors):
    groups = [{v % width for v in positions} for positions in errors]
    found = []
    for k in range(width+1):
        for choice in combinations(range(width), k):
            subset = set(choice)
            if any(subset.issuperset(small) for small in found):
                continue
            if all(not subset.isdisjoint(g) for g in groups):
                found.append(list(choice))
    return found


def bucket():
    return defaultdict(Counter)


def verify():
    ordinary = defaultdict(bucket)
    locked = defaultdict(bucket)
    paired = defaultdict(bucket)
    exposure = defaultdict(Counter)
    selected, gaps, original = {}, {}, set()
    legal = two_input_tables(4)
    for group in ("held", "outside"):
        for row in rows(group+".csv"):
            w, o, s = [int(row[k]) for k in ("wire", "offset", "stride")]
            original.add((group, w, o, s))
            if group == "held":
                continue
            xs = [int(c, 16) for c in row["inputs"]]
            observed = as_tuple(int(row["B"], 16), 34)
            facts = frozenset((x, w >> x & 1) for i, x in enumerate(xs) if not observed[i])
            compatible = [v for v in legal if all(v >> x & 1 == y for x, y in facts)]
            if compatible and any(a > (w >> x & 1) for a, x in zip(observed, xs)):
                ensure(len(compatible) == 1, "nonunique silent fit")
                guess = compatible[0]
                selected[w, o, s] = (facts, guess)
                gaps[w, o, s] = {j for j, x in enumerate(xs[2:18])
                                  if (guess >> x & 1) and not (w >> x & 1)}
    ensure(len(original) == 8064 and len(selected) == 523, "selection")
    schedule = dict(calendars())
    pending = {(key, tag) for key in selected for tag in schedule}
    for row in rows("turns.csv"):
        group = row["group"]
        key = w, o, s = tuple(int(row[k]) for k in ("wire", "offset", "stride"))
        unit = [(o+s*i) % 16 for i in range(16)]
        tag = name, phase, step = row["schedule"], int(row["phase"]), int(row["step"])
        if group != "silent":
            original.remove((group, *key))
            ensure(tag == ("ordinary", -1, -1) and not row["blind"] and
                   row["force"] == row["errors"] == "0", "ordinary case")
            xs = [0, 0]+unit*3
            q = tuple(w >> x & 1 for x in xs)
            for who in ("B", "R", "Z"):
                trace = execute(xs, q, who)
                check_trace(row, who, trace)
                ordinary[group][who].update(inspect(q, trace, frozenset()))
            continue

        pending.remove((key, tag))
        facts, guess = selected[key]
        large = schedule[tag]
        xs = unit*6
        q = tuple(w >> x & 1 for x in xs)
        ensure(not row["Z"] and int(row["force"], 16) == sum(2**i for i in large)
               and int(row["errors"], 16) == sum(2**i for i in gaps[key]), "exposure")
        category = name if name != "rotate" else "step"+str(step)
        action = {}
        for who in ("R", "B", "blind"):
            trace = execute(xs, q, who, facts, large)
            check_trace(row, who, trace)
            action[who] = trace[0]
            locked[category][who].update(inspect(q, trace, large))
            if who == "R":
                exposure[category+"_"+str(phase)].update(
                    cases=1, touched=int(any(i % 16 in gaps[key] for i in large)),
                    detected=int(trace[2] != 0), recovered=int(trace[0][-16:] == q[-16:]))
        action["none"] = tuple(guess >> x & 1 for x in xs)
        for title, (new, ref) in {"physical": ("blind", "none"), "receipt": ("R", "blind"),
                                  "blocked": ("B", "blind"), "combined": ("R", "none")}.items():
            paired[category][title].update(contrast(q, action[new], action[ref]))

    ensure(not pending and not original, "missing follow-up")
    expected = dict(ordinary=ordinary, locked=locked, paired=paired)
    ensure(json.loads((HERE/"rotated.json").read_text()) == expected, "cycle costs or choices")
    checks = dict(schedules=exposure,
                  covers={str(m): fixed_cover(m, gaps.values()) for m in (4, 8)},
                  error_positions=dict(Counter(str(len(g)) for g in gaps.values())))
    ensure(json.loads((HERE/"witnesses.json").read_text()) == checks, "coverage")
    print("Checked 8,064 unforced histories, 17,259 calendars and all paired bills.", flush=True)


if __name__ == "__main__":
    verify()
