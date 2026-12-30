"""Independent check via movements between ranks and partial directed paths."""

from collections import Counter, defaultdict
from functools import lru_cache
from itertools import combinations
import json
from math import comb
import sys

import audit_core as core

METHODS = ("strict", "forward", "both", "cycle")
ALL = core.FULL
OBSERVED = "201"
SPEEDY = {3, 5}


def successor(a, b):
    return dict(zip(a, b))


def route(start, motion):
    positions = [start]
    for rule in motion:
        previous = core.SYMBOLS[positions[-1]]
        new = "".join(rule[int(char)-1] for char in previous)
        positions.append(core.SYMBOLS.index(new))
    return tuple(positions)


def alternatives(code, offset):
    pattern = [int(c) for c in code]
    actual = (pattern*4)[offset:offset+13]
    order = [core.SYMBOLS[x] for x in actual]
    motion = tuple(core.relative(a, b) for a, b in zip(order, order[1:]))
    return actual, motion, [route(j, motion) for j in range(6)]


def contracts(code):
    a = tuple(map(int, code))
    b = a[1:]+a[:1]
    for i in range(64):
        which = [k for k, value in enumerate(f"{i:06b}"[::-1]) if value == "1"]
        yield "keep"+str(len(which)), i, {a[k]: b[k] for k in which}
    for i, (x, y) in enumerate(combinations(range(6), 2)):
        v = list(b)
        v[x], v[y] = v[y], v[x]
        yield "split", i, successor(a, v)
    c = (a[0], a[2], a[1], *a[3:])
    yield "reordered", 0, successor(c, c[1:]+c[:1])


def extendible(pairs):
    # If each vertex has at most one predecessor and successor, a collection
    # of paths can be joined. A closed proper subcycle can never be extended.
    links = dict(pairs)
    if len(links) != len(pairs) or len(set(links.values())) != len(pairs):
        return False
    for x in links:
        path = set()
        while x in links:
            if x in path:
                return len(path) == 6
            path.add(x)
            x = links[x]
    return True


extendible = lru_cache(maxsize=65536)(extendible)


def try_path(system, proposals, trace=False):
    # No use of a complete cycle catalog to test a partial path.
    out = set(system)
    into = set(system.values())
    stored = frozenset(system.items())
    choice = [0]*4
    admitted = [0]*4
    listed = [[] for _ in range(13)]
    walked = [frozenset()]*6
    for t in range(7):
        possible = [[], [], [], []]
        for i, p in enumerate(proposals):
            if t:
                walked[i] = walked[i] | {(p[t-1], p[t])}
            unknown = walked[i] - stored
            if not unknown:
                possible[0].append(i)
            if not any(a in out for a, b in unknown):
                possible[1].append(i)
                if not any(b in into for a, b in unknown):
                    possible[2].append(i)
                    if extendible(stored | walked[i]):
                        possible[3].append(i)
        # After six edges the same tests will recur. Future appearances of
        # these earlier types use only the maps still possible at that time.
        for pos in (range(6, 13) if t == 6 else [t]):
            for j, indices in enumerate(possible):
                if indices:
                    admitted[j] += 2**pos
                    if all(proposals[k][pos] in SPEEDY for k in indices):
                        choice[j] += 2**pos
            if trace:
                listed[pos] = sorted(proposals[k][pos] for k in possible[0])
    return choice, admitted, listed


def equivalent(ceil, cases, code, selected):
    # For a given first displayed permutation, subsequent displayed inputs
    # agree exactly when all relative rank moves agree. There are six possible
    # first permutations and two clocks.
    by_history = {}
    for length in range(13):
        groups = defaultdict(list)
        for k, case in enumerate(cases):
            groups[case["motion"][:length]].append(k)
        for key, bundle in groups.items():
            winners = sum(cases[i]["good"] >> length & 1 for i in bundle)
            report = ceil["prefix"][length]
            upper = winners if winners == len(bundle) else 0
            report.update(dict(groups=12, sites=12*len(bundle), gain=12*winners, upper=12*upper,
                               disputed=12*int(0 < winners < len(bundle)), denied=12*(winners-upper),
                               actions=12*sum((cases[i]["reference"] >> length) & 1 for i in bundle)))
            if length == 12:
                by_history[key] = bundle
    for bundle in by_history.values():
        gains = [cases[i]["good"] for i in bundle]
        n = sum(x.bit_count() for x in gains)
        shared = sum(all(g >> j & 1 for g in gains) for j in range(13))*len(gains)
        ceil["full"].update(dict(groups=12, sites=12*len(bundle),
                                 disputed=12*int(len(set(gains)) > 1), gain=12*n,
                                 upper=12*shared, denied=12*(n-shared)))
    for i, case in enumerate(cases):
        for k in by_history[case["motion"]]:
            if case["good"] == cases[k]["good"]:
                continue
            original = core.SYMBOLS[int(code[i])]
            second = core.SYMBOLS[int(code[k])]
            paired = "".join(str(second.index(original[int(p)])) for p in OBSERVED)
            selected.setdefault("twin_a", (code, i, OBSERVED, "keep6", 63))
            selected.setdefault("twin_b", (code, k, paired, "keep6", 63))


def count_layer(totals):
    report, starts, payments = Counter(), Counter(), Counter()
    for (mask, admitted, good, regular), weight in totals.items():
        n = 12*weight
        fast = (mask & good).bit_count()
        slow = mask.bit_count()-fast
        payments[fast, slow] += n
        delta = mask ^ regular
        starts[core.first(delta)] += n
        for key, v in dict(cases=1, decisions=13, changed=mask != regular, changed_jobs=delta.bit_count(),
                           extra=(delta & mask).bit_count(), lost=(delta & regular).bit_count(),
                           good=fast, harmful=slow, missed=good.bit_count()-fast, hurt_sites=slow != 0,
                           silent=mask == 0, empty=13-admitted.bit_count(), empty_end=admitted != ALL).items():
            report[key] += v*n
    return dict(tally=report, first=starts, cost=core.budget(payments, "work"))


def material(q, ages, wait):
    t = 16*q
    blocked = min(ages[:2]) == 1
    b = t+4-int(not blocked)
    jam = int(wait == 0 and blocked)
    a = t+4+wait+4*jam
    c = t+8
    return [(t, t+4, wait, t+4+wait, a, a+1),
            (b, b, 0, b, b+3*jam, b+1+3*jam),
            (c, c, 0, c, c+jam, c+1+jam)]


def witness(tag, item):
    code, offset, ports, layer, n = item
    schedules, relative, proposals = alternatives(code, offset)
    links = next(d for k, num, d in contracts(code) if (k, num) == (layer, n))
    masks, _, refs = try_path(links, proposals, True)
    all_links = successor(map(int, code), map(int, code[1:]+code[:1]))
    ref = try_path(all_links, proposals)[0][0]
    gain = core.indicator(x in SPEEDY for x in schedules)
    given = [tuple(map(int, core.SYMBOLS[x])) for x in schedules]
    source = [material(i, tuple(map(int, core.SYMBOLS[int(c)])), 0) for i, c in enumerate(code+code[0])]
    initial = [material(i+7, (2, 2, 2) if i == 0 else (1, 1, 1), int(i >= 2)) for i in range(6)]
    def real(t):
        return 5*t+37
    frames, archive, current, baseline = [], [], [], []
    for i, ages in enumerate(given):
        tick = 16*(13+i)+4
        frames.append((real(tick), tuple(real(tick-ages[int(port)]) for port in ports)))
        a = material(i+13, ages, 1-(ref >> i & 1))[0]
        archive.append([real(a[j]) for j in (0, 1, 3, 4, 5)])
        current.append(material(i+13, ages, 1-(masks[0] >> i & 1)))
        baseline.append(material(i+13, ages, 1))
    return dict(tag=tag, cycle=code, offset=offset, ports=ports, method="strict", layer=layer, number=n,
                frames=frames, a_history=archive, links=sorted(links.items()), receipts=[15, 15, 15, 3, 15, 3],
                whole=ref, benefit=gain, actions=dict(zip(METHODS, masks)), candidates=refs, chosen=current,
                held=baseline, warm=initial, donor=source)


def independent(split):
    all_codes = core.cycles(split)
    costs = defaultdict(lambda: {k: Counter() for k in METHODS})
    cert = {k: dict(all_starts=Counter(), minimum=Counter()) for k in METHODS}
    ceil = dict(prefix=[Counter() for _ in range(13)], full=Counter(), identical_display=0)
    selected = {}
    for code in all_codes:
        ref = successor(map(int, code), map(int, code[1:]+code[:1]))
        cases = []
        for i in range(6):
            actual, motion, proposals = alternatives(code, i)
            ref_actions, _, detail = try_path(ref, proposals, True)
            cases.append(dict(motion=motion, proposals=proposals, reference=ref_actions[0],
                              good=core.indicator(w in SPEEDY for w in actual)))
            if ref_actions[0] and len(detail[-1]) > 1:
                selected.setdefault("unresolved", (code, i, OBSERVED, "keep6", 63))
            if core.segments(ref_actions[0])["single_again"]:
                selected.setdefault("again", (code, i, OBSERVED, "keep6", 63))
        equivalent(ceil, cases, code, selected)
        observed = [set() for _ in METHODS]
        for label, num, links in contracts(code):
            accepted = [True]*4
            for i, case in enumerate(cases):
                action, alive, _ = try_path(links, case["proposals"])
                for j, k in enumerate(METHODS):
                    accepted[j] &= action[j] == case["reference"]
                    costs[label][k][action[j], alive[j], case["good"], case["reference"]] += 1
                if action[0] & ~case["good"]:
                    key = "missing" if label.startswith("keep") else label
                    new = (code, i, OBSERVED, label, num)
                    if key not in selected or (code, i, num) < (selected[key][0], selected[key][1], selected[key][4]):
                        selected[key] = new
            if label.startswith("keep"):
                for j, k in enumerate(METHODS):
                    if accepted[j]:
                        observed[j].add(num.bit_count())
                        cert[k]["all_starts"][label[-1]] += 1
        for j, k in enumerate(METHODS):
            cert[k]["minimum"][str(min(observed[j]))] += 1
    layers = {key: {m: count_layer(t) for m, t in row.items()} for key, row in costs.items()}
    count = len(all_codes)*72
    for label, row in layers.items():
        times = comb(6, int(label[-1])) if label.startswith("keep") else (15 if label == "split" else 1)
        if any(side["tally"]["cases"] != times*count for side in row.values()):
            raise ValueError("denominator")
    return core.bare(dict(data=dict(sites=count, ceiling=ceil, layers=layers, certificates=cert),
                          traces=[witness(k, selected[k]) for k in sorted(selected)]))


def calibration():
    return core.expect(core.load("calibration.json"), independent("dev"), "calibration")


def check_all():
    first, second = core.check_split("dev"), core.check_split("main")
    small = calibration()
    expected = independent("main")
    main = core.expect(core.load("controls.json"), expected["data"], "controls")
    traces = [json.loads(row) for row in (core.ROOT/"traces.jsonl").read_bytes().splitlines()]
    details = core.expect(traces, expected["traces"], "traces")
    return dict(dev=first, main=second, calibration=small, controls=main,
                traces=details, witnesses=len(traces),
                scalars=first["scalars"]+second["scalars"]+small+main+details,
                cells=first["cells"]+second["cells"])


if __name__ == "__main__":
    if sys.argv[1:] == ["dev"]:
        print(calibration())
    elif sys.argv[1:] == ["main"]:
        print(json.dumps(check_all(), sort_keys=True, separators=(",", ":")))
    else:
        raise SystemExit("select dev or main")
