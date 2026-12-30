"""Independent, non-recursive replay of partial travel and all alternative paths."""

from collections import Counter, defaultdict
from functools import lru_cache
from string import digits, ascii_uppercase

from reconstruct import check, packed, queue, reader, require


SHARED = ("live", "stops", "gear", "fast", "fresh", "stick")
SEPARATE = ("blank", "wipe", "carry", "skip5", "reverse", "no2", "no3", "no7", "no8")
IMPRESS = (2, 3, 7, 8)
ALPHABET = digits+ascii_uppercase


def settings(tag):
    length, slope, letter = {"small": (32, 3, "M"), "wide": (48, 3, "W"),
                             "steep": (48, 5, "S")}[tag]
    for i in range(length*length*6):
        head, choice = divmod(i, 3)
        head, right = divmod(head, length)
        high, left = divmod(head, length)
        yield dict(key=f"{letter}{i:05d}", n=length, slope=slope, height=24+8*high,
                   j=left, k=right, middle=("FG", "AG", "FB")[choice])


@lru_cache(maxsize=None)
def projection(middle, arm):
    """Linear relief can be propagated separately from each preceding deposit.

    Every intervening draw and relaxation subtracts a known nonnegative amount
    before flooring at zero. No intervening state from the live code is needed.
    """
    jobs = ("AG FB FG FG X AB AB FG FG X AB AB".replace("X", middle)).split()
    bills = []
    for i, pair in enumerate(jobs):
        for pin in pair:
            previous = []
            for j in IMPRESS:
                if j >= i or arm in ("blank", "no"+str(j)):
                    continue
                removed = 2*(i-j)
                for t in range(j+1, i):
                    if pin not in jobs[t] or arm == "carry" or (t == 5 and arm == "skip5"):
                        continue
                    if arm == "wipe":
                        removed = 100
                        break
                    removed += 13 if jobs[t].endswith(pin) else 12
                index = int(j in (3, 8)) ^ int(arm == "reverse")
                previous.append((index, removed))
            bills.append(("AFBG".index(pin), previous))
    return bills


@lru_cache(maxsize=None)
def profile(n, slope, h, position):
    return tuple(h-slope*min((position-j) % n, (j-position) % n)
                 for j in (0, n//4, n//2, n*3//4))


def received(spec, arm):
    curves = [profile(spec["n"], spec["slope"], spec["height"], spec[k]) for k in ("j", "k")]
    codes = []
    for coordinate, contributions in projection(spec["middle"], arm):
        value = 0
        for source, subtracted in contributions:
            travel = curves[source][coordinate]-subtracted
            if travel > value:
                value = travel
        codes.append(value)
    return list(zip(codes[::2], codes[1::2]))


def encode(seq):
    return "x"+"".join(ALPHABET[t] for t in seq)


@lru_cache(maxsize=None)
def combined(a, b):
    demand = sum(k for w in (12-a, 13-b) for k in range(1, 2*w, 2))
    return demand <= 32


def recover(key, arm, pairs, record):
    choices = []
    times = []
    for i, (a, b) in enumerate(pairs):
        safe = a >= 8 and b >= 9
        if arm == "stops":
            move = safe
        elif arm in ("gear", "blank", "fast", "fresh"):
            move = arm == "fast"
        else:
            move = combined(a, b) or (arm == "stick" and ("j" in choices or "f" in choices))
        choices.append("g" if not move else "f" if safe else "j")
        times.append({"g": 6, "f": 4, "j": 10}[choices[-1]] +
                     (2 if i in IMPRESS and arm != "blank" else 0))
    s = "".join(choices)
    check(record, dict(key=key, mode=s, left=encode(a for a, _ in pairs),
                      right=encode(b for _, b in pairs), entry=encode(times)), arm)
    return s, tuple(times)


def compare_cost(a, b):
    if max(x-y for x, y in zip(a, b)) > 0:
        return "h"
    if tuple(a) == tuple(b):
        return "f"
    return "g"


def assess(key, modes, times, phase):
    current = modes["live"]
    wait = [queue(t, phase) for t in times["gear"]]
    actual = [queue(t, phase) for t in times["live"]]
    always = [queue(t, phase) for t in times["fast"]]
    old = all(current[i] == "g" and wait[i][0] < always[i][0] and
              all(x <= y for x, y in zip(wait[i], always[i])) for i in range(2))
    differences = [sum(t[j] for t in actual)-sum(t[j] for t in wait) for j in range(3)]
    results = "".join(map(compare_cost, actual, wait))
    opportunities = "".join(map(compare_cost, always, wait))
    together = (current[5] == "f" and modes["no2"][5] == modes["no3"][5] == "g")
    second = (current[10] == "f" and modes["no7"][10] == modes["no8"][10] == "g")
    local = together and second and current == "gggggfggggfg"
    passed = old and local and "h" not in results and min(differences) < 0
    needed = passed and modes["skip5"][6] == "f"
    return dict(key=key, d=phase, old=int(old), joint=int(together), again=int(second),
                once=int(current[5] == "f" and current[6] == "g"),
                repeat=int(current[5] == current[6] == "f"), local=int(local),
                success=int(passed), needed=int(needed),
                moves=current.count("f")+current.count("j"), jams=current.count("j"),
                potential=opportunities.count("g"), used=results.count("g"),
                harm=results.count("h"), change_a=differences[0], change_b=differences[1],
                change_c=differences[2], if_direct=opportunities)


def inspect_costs(register, modes, times):
    for arm in SHARED+SEPARATE:
        ref = "blank" if arm == "gear" else "gear"
        bucket = register[arm, ref, "all"]
        for k in range(12):
            bucket[times[arm][k], times[ref][k]] += 1
    first = min((t for t, v in enumerate(modes["live"]) if v != "g"), default=None)
    for i in range(12):
        window = ("none" if first is None else "before" if i < first
                  else "after" if i > first else "at")
        register["live", "gear", window][times["live"][i], times["gear"][i]] += 1
        if i in IMPRESS:
            register["gear", "blank", "charge"][times["gear"][i], times["blank"][i]] += 1


def audit_costs(register, bills):
    calculated = {}
    for (arm, ref, label), counts in register.items():
        for d in (1, 5):
            for j, k in enumerate("abc"):
                new, old, diff = Counter(), Counter(), Counter()
                for (x, y), m in counts.items():
                    a = queue(x, d)[j]
                    b = queue(y, d)[j]
                    new[a] += m
                    old[b] += m
                    diff[a-b] += m
                limit = [12, 3, 3][j]
                late = new.total()-sum(new[t] for t in range(limit+1))
                last = old.total()-sum(old[t] for t in range(limit+1))
                gains = [p for p in diff if p < 0]
                losses = [p for p in diff if p > 0]
                record = dict(arm=arm, ref=ref, window=label, d=d, side=k, jobs=old.total(),
                              total=sum(u*m for u, m in new.items()), worst=max(new),
                              change=sum(u*m for u, m in diff.items()),
                              late=late, late_diff=late-last,
                              faster=sum(diff[p] for p in gains), slower=sum(diff[p] for p in losses),
                              saved=-sum(p*diff[p] for p in gains), lost=sum(p*diff[p] for p in losses))
                calculated[arm, label, d, k] = record
    for raw in bills:
        key = raw["arm"], raw["window"], int(raw["d"]), raw["side"]
        check(raw, calculated.pop(key), "carry costs")
    require(not calculated, "missing cost rows")


def classify(key, contacts, modes, results):
    a, b = contacts[5]
    shots = modes["live"]
    second = modes["stops"][6] == "f"
    hypothetical = modes["skip5"][6] == "f"
    local_pass = shots[5] == "f"
    stall = shots[5] == "j"
    joint = results[0]["joint"]
    return dict(key=key, a=a, b=b, u=max(12-a, 0), v=max(13-b, 0),
                primary=shots[5:7], ideal=modes["stops"][5:7],
                skip=modes["skip5"][5:7], carry=modes["carry"][5:7], wipe=modes["wipe"][5:7],
                opposite=int(local_pass and results[0]["if_direct"][5] == "g"
                             and results[1]["if_direct"][5] == "h"),
                assembled=joint, local=int(local_pass), jam=int(stall),
                return_after_debit=int(local_pass and shots[6] == "g" and hypothetical),
                return_after_decay=int(local_pass and shots[6] == "g" and not hypothetical),
                reversed=int(modes["reverse"][5] != shots[5]),
                double=int(local_pass and second), missing=int(local_pass and not joint),
                boundary=int(second != (a >= 22 and b >= 24)),
                bypass=int(hypothetical != (a >= 10 and b >= 11)))


def audit(data, tag):
    def stream(name):
        return reader(data, tag+"_"+name)
    catalog, scores = stream("settings"), stream("scores")
    paths = {arm: stream(arm) for arm in SHARED+SEPARATE}
    clock = stream("times")
    for d in (1, 5):
        for t in (4, 6, 8, 10, 12):
            a, b, c = queue(t, d)
            check(next(clock), dict(d=d, entry=t, a=a, b=b, c=c), "arrival clock")
    bills = defaultdict(Counter)
    outcomes, groups, facts = defaultdict(Counter), defaultdict(Counter), []
    for spec in settings(tag):
        check(next(catalog), spec, "geometry")
        key = spec["key"]
        raw = received(spec, "live")
        modes, times = {}, {}
        for arm, rows in paths.items():
            contact = raw if arm in SHARED else received(spec, arm)
            modes[arm], times[arm] = recover(key, arm, contact, next(rows))
        inspect_costs(bills, modes, times)
        results = []
        for d in (1, 5):
            result = assess(key, modes, times, d)
            check(next(scores), result, "whole sequence")
            results.append(result)
            for field, value in result.items():
                if field not in ("key", "d", "if_direct"):
                    outcomes[d][field] += value
            outcomes[d].update(n=1, idle=int(result["moves"] == 0),
                               no_opportunity=int(result["potential"] == 0),
                               affected=int(result["harm"] > 0))
            for arm in modes:
                summary = groups[d, arm]
                label = "".join(compare_cost(queue(a, d), queue(b, d))
                                for a, b in zip(times[arm], times["gear"]))
                summary.update(n=1, moves=12-modes[arm].count("g"), jams=modes[arm].count("j"),
                               split=int(modes[arm] != modes["live"]),
                               used=label.count("g"), harm=label.count("h"),
                               hit=int(modes[arm][5] == "f"),
                               repeat=int(modes[arm][5:7] == "ff"),
                               exact=int(modes[arm] == "gggggfggggfg"),
                               gain=int("g" in label and "h" not in label),
                               harmed=int("h" in label))
        facts.append(classify(key, raw, modes, results))
    audit_costs(bills, stream("bills"))
    require(all(next(t, None) is None for t in (catalog, scores, clock, *paths.values())),
            "extra paired-imprint rows")
    overview = [dict(d=key, **r) for key, r in outcomes.items()]
    controls = [dict(d=d, arm=arm, **v) for (d, arm), v in groups.items()]
    return {tag+"_review.csv": packed(overview), tag+"_controls.csv": packed(controls),
            tag+"_boundary.csv": packed(facts)}
