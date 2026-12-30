"""Closed-form audit. No imports from the replay or its handoff logic."""

from collections import Counter
from functools import lru_cache
import json
from pathlib import Path

RULES = ("own", "peer", "both", "either")
MODES = ("stay", "short", "move")
PRESS = dict(stay=(0, 2), short=(0, 1), move=(4, 2))
PAIRS = ("stay_move", "short_move", "stay_short")


def compare(actual, expected, name="root"):
    if type(actual) is not type(expected):
        raise ValueError((name, type(actual), type(expected)))
    if type(actual) is dict:
        if actual.keys() != expected.keys():
            raise ValueError((name, actual.keys() ^ expected.keys()))
        return sum(compare(actual[k], v, name+"/"+k) for k, v in expected.items())
    if type(actual) is list:
        if len(actual) != len(expected):
            raise ValueError((name, len(actual), len(expected)))
        return sum(compare(x, y, name+"/"+str(i)) for i, (x, y) in enumerate(zip(actual, expected)))
    if actual != expected:
        raise ValueError((name, actual, expected))
    return 1


def bare(value):
    return json.loads(json.dumps(value))


def stamp(key):
    return str(key) if key is not None else "-"


# Each tuple consists of elapsed, voluntary hold, preparation, processing and limit.
def closed(p, w, e, offset, length):
    request = w+p-e
    b = length+3*int(request == offset)
    a = request+1 if request < offset else max(request, offset+b)+1
    return (a+e, w, p, 1, p+3), (b, 0, 0, length, 2)


def before(limited, habit):
    schedule = [closed(0, 0, 0, x, 2) for x in (4, 0)]
    for is_long, advance in zip((0, 0, 1, 1)*2, (0, 0, 0, 0, 0, 1, 0, 1)):
        pause = 2 if habit and not (limited and is_long) else 0
        schedule.append(closed(is_long*(6 if limited else 4), pause, advance, 0, 2))
    return schedule


def score(old, new):
    sides = []
    for i in (0, 1):
        base = [r[i][0] for r in old]
        time, wait, prep, service, bound = zip(*(r[i] for r in new))
        hist = Counter(d-b for d, b in zip(time, base, strict=True))
        late = sum(t > l for t, l in zip(time, bound))
        sides.append(dict(jobs=len(base), total=sum(time), wait=sum(wait), prep=sum(prep),
                          service=sum(service), queue=sum(time)-sum(wait)-sum(prep)-sum(service),
                          worst=max(time), worst_change=max(time)-max(base), late=late,
                          late_change=late-sum(b > l for b, l in zip(base, bound)),
                          saved=sum(base)-sum(time), slower=sum(n for d, n in hist.items() if d > 0),
                          faster=sum(n for d, n in hist.items() if d < 0)))
    return sides


def earlier(limited=False):
    low, high = before(limited, False), before(limited, True)
    return {label: score([low[x] for x in ids], [high[x] for x in ids])
            for label, ids in (("all", range(10)), ("short", (2, 3, 6, 7)), ("long", (4, 5, 8, 9)))}


def account(n, mode, limited, short_early, long_early):
    # Since windows clear, total costs are invariant to a permutation of whole jobs.
    f, d = PRESS[mode]
    initial = before(limited, True)
    fixed = [closed(0, 2, 0, f, d)]*3
    go = [closed(0, 0, 0, f, d)]*3
    normal = []
    actual = []
    for p, w, count in ((0, 2, short_early), (6 if limited else 4, 0 if limited else 2, long_early)):
        plain = closed(p, w, 0, f, d)
        normal += [plain]*(2*n)
        actual += [plain]*(2*n-count)+[closed(p, w, 1, f, d)]*count
    baseline = initial+actual+fixed
    return (score(initial+normal+fixed, baseline),
            (score(baseline, baseline), score(baseline, initial+actual+go)),
            (score(fixed, fixed), score(fixed, go)))


account = lru_cache(maxsize=1024)(account)


def history(n, number):
    # A bit field enumerates 2n second jobs, one per pair of like preparations.
    bits, attr = divmod(number, 8)
    reverse, delay_index = divmod(attr, 4)
    lag = (0, 10, 32, 64)[delay_index]
    arrivals = [16*q for q in range(10, 11+4*n)]
    advances = [[], []]
    for i in range(2*n):
        if bits & (1 << i):
            q = 11+2*i
            advances[(i+reverse) % 2].append(q)
            arrivals[q-10] -= 1
    return lag, advances, arrivals


def test_values(own, peer):
    # Set-valued logic: no receipt permits either outcome.
    a, b = [(False, True) if x is None else (x,) for x in (own, peer)]
    def fixed(values):
        return next(iter(values)) if len(values) == 1 else None
    return dict(own=own, peer=peer, both=fixed({x and y for x in a for y in b}),
                either=fixed({x or y for x in a for y in b}))


def evaluate(mode, lag, advances, cut):
    # Shortened service and moved service both clear the old queue. Only the
    # latter occupies the later position. Unseen data cannot be used.
    slow = (mode == "stay", mode == "move")
    statements = (not slow[0], slow[1])
    visible = tuple(sum(16*q+lag+2+4*i+int(slow[i]) <= cut for q in group)
                    for i, group in enumerate(advances))
    votes = tuple(statements[i] if count else None for i, count in enumerate(visible))
    return visible, statements, test_values(*votes)


def metric():
    return dict(sides=[Counter(), Counter()], peak=[Counter(), Counter()])


def include(book, scores, weight=1):
    for i, values in enumerate(scores):
        for k, v in values.items():
            book["sides"][i][k] += weight*v
        book["peak"][i][str(values["worst"])] += weight


def summary(n, mode, limited):
    # Pool by multiplicity and decision first. Distinguish explicit keeps from missing votes.
    counts = Counter()
    sched = Counter()
    runs = 8 << (2*n)
    cut = 16*(10+4*n)
    for number in range(runs):
        lag, advances, _ = history(n, number)
        visible, raw, votes = evaluate(mode, lag, advances, cut)
        first, second = map(len, advances)
        any_early = first+second > 0
        cost = dict(stay=first, short=0, move=second)[mode]
        u, v = [x > 0 for x in visible]
        sched.update(dict(runs=1, early=first+second, none=int(not any_early),
                          late_only=int(any_early and not (u or v)), own_only=int(u and not v),
                          peer_only=int(v and not u), both=int(u and v), available=int(u or v),
                          added_cost=cost, cost_runs=int(cost > 0)))
        counts[first, second, votes["own"], votes["peer"]] += 1
    arrive = metric()
    arms = {}
    for (s, l, u, v), mult in counts.items():
        normal, full, last = account(n, mode, limited, s, l)
        include(arrive, normal, mult)
        for key, vote in dict(**test_values(u, v), erase=None, tail=None, keep=False, stop=True).items():
            if key not in arms:
                arms[key] = dict(all=metric(), last=metric(), choices=Counter(),
                                 fork=Counter(), effect=Counter())
            arm = arms[key]
            drop = vote is True
            arm["choices"].update(dict(runs=mult, dropped=mult*drop, pending=mult*(vote is None),
                                       kept=mult*(vote is False), safe=mult*(drop and mode == "move"),
                                       mistaken=mult*(drop and mode != "move"),
                                       missed=mult*(not drop and mode == "move"), other=0))
            arm["fork"][stamp(cut if drop else None)] += mult
            arm["effect"][stamp(cut+1+(mode == "stay") if drop else None)] += mult
            include(arm["all"], full[drop], mult)
            include(arm["last"], last[drop], mult)
    return dict(schedule=sched, arms=arms, arrival=arrive)


def differences(book, a, b, name, limited):
    cost = dict(stay=(-9, -9), move=(6, 0), short=(-6, -9))[a[0]]
    _, (seen, directions, initial) = a
    _, (also, other, _) = b
    for i, p in enumerate((0, 6 if limited else 4)):
        common = min(seen[i], also[i]) > 0
        for kind in ("mask", "swap"):
            label = f"{name}/{p}/{kind}"
            edit = common and (kind == "mask" or directions[i] != other[i])
            book["edits"].setdefault(label, Counter()).update(
                dict(runs=1, eligible=int(common), changed=int(edit)))
            # The earliest common observation is also the earliest received one.
            # An edited value matters only if there is no later eligible receipt.
            pair = [initial["own"], initial["peer"]]
            if edit and seen[i] == 1:
                pair[i] = None if kind == "mask" else other[i]
            new = test_values(*pair)
            for key in RULES:
                diff = int(new[key] is True)-int(initial[key] is True)
                book["changes"].setdefault(label+"/"+key, Counter()).update(
                    dict(changed=int(initial[key] != new[key]), action=abs(diff), result=abs(diff),
                         fewer=max(-diff, 0), more=max(diff, 0), saved_a=diff*cost[0], saved_b=diff*cost[1]))


def comparison(n, label, limited):
    l, r = label.split("_")
    result = dict(events=Counter(), visit=Counter(), view=Counter(), actions=Counter(),
                  edits={}, changes={})
    for number in range(8 << (2*n)):
        lag, advances, ticks = history(n, number)
        left, right = [evaluate(m, lag, advances, ticks[-1]) for m in (l, r)]
        clock = min((16*group[0]+lag+2+4*i for i, group in enumerate(advances)
                     if group and left[1][i] != right[1][i]), default=None)
        visit = next((t for t in ticks if clock is not None and clock <= t), None)
        same = clock is None or clock > ticks[-1]
        result["events"][stamp(clock)] += 1
        result["visit"][stamp(visit)] += 1
        result["view"].update(dict(pairs=1, same=int(same), packet_same=int(same),
                                   same_opposite=int(same and r == "move"),
                                   too_late=int(clock is not None and same)))
        for key in RULES:
            fork = (left[2][key] is True) != (right[2][key] is True)
            result["actions"][key+"/fork"] += int(fork)
            result["actions"][key+"/visible_no_fork"] += int(not same and not fork)
        differences(result, (l, left), (r, right), "first", limited)
        differences(result, (r, right), (l, left), "second", limited)
    return result


def predicted(n, limited=False):
    sites = {m: summary(n, m, limited) for m in MODES}
    pairs = {key: comparison(n, key, limited) for key in PAIRS}
    return bare(dict(earlier=earlier(limited), study=dict(groups=n, sites=sites, comparisons=pairs)))


def read(name):
    return json.loads(Path(__file__).with_name(name).read_text(encoding="utf-8"))


def check_data(name, n, limited=False):
    return compare(read(name), predicted(n, limited), name)
