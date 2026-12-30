"""Independent verification of the explanatory records on the held grid.

Enumerate singletons and triples in source order. Filter a separate set of
possible signed response functions to certify unresolved decisions.
"""

from collections import Counter
from functools import lru_cache
from itertools import combinations
import json

from receipt_check import bits, check, generate, lines, load, parse, settings


@lru_cache(maxsize=1)
def functions():
    """All products with either overall orientation, indexed by plate code."""
    family = []
    for m in range(6):
        for group in combinations(range(5), m):
            for orientation in (1, -1):
                responses = []
                for x in range(32):
                    a = orientation
                    for j in group:
                        if not (x >> j) & 1:
                            a = -a
                    responses.append(a)
                family.append(responses)
    return family


def directions(observed, current):
    choices = [row[current] for row in functions()
               if all(row[x] == sign for x, sign in observed)]
    check(choices, "all explanations excluded")
    return set(choices), len(choices)


def shortest(usable, jobs, target):
    """For these schedules, try the one- and three-board cases directly."""
    by_code = {}
    for j in sorted(usable):
        word = jobs[j][0]
        if word == target:
            return [j]
        by_code.setdefault(word, []).append(j)
    for a, b in combinations(sorted(usable), 2):
        wanted = jobs[a][0] ^ jobs[b][0] ^ target
        for c in by_code.get(wanted, ()):
            if c > b:
                return [a, b, c]
    return None


def history(index, key, ledger, forks, evidence, groups, counts):
    check(index == evidence["index"] == ledger["index"] == forks["index"], "record")
    events = ledger["events"]
    jobs = generate(key, events["actual"])
    old = parse(events["old"], len(jobs))
    messages = sorted((64*j + r[6], j) for j, r in enumerate(jobs))
    chain = bytes([key[5], key[7]+key[8]])
    pointer = 0
    usable = set()
    constraints = []
    voted = functions()
    result = []
    fresh = set()
    cut = None
    last = None
    for i, row in enumerate(jobs):
        x, _, t = row[:3]
        arrivals = []
        while pointer < len(messages) and messages[pointer][0] <= i*64:
            _, j = messages[pointer]
            check(j < i, "early exposure")
            p, _, w, b, end, _, _ = jobs[j]
            arrivals.extend([p, w, b, end-w])
            last = j
            before_last = len(constraints)
            if 2*b != w:
                sign = 1 if 2*b > w else -1
                usable.add(j)
                constraints.append((p, sign))
                voted = [v for v in voted if v[p] == sign]
            pointer += 1
        chain += bytes([len(arrivals)//4] + arrivals + [x])
        # Encode every ordered local message, current plate and earlier wait.
        # No absolute time, clamp position, job index or future values.
        if chain not in groups:
            groups[chain] = (len(groups), [])
        if old[i]:
            groups[chain][1].append((i, index, row[1] < 0, t == 0))
        chain += bytes([t])
        unseen = x not in fresh
        fresh.add(x)
        if not old[i]:
            continue
        counts["active"] += 1
        decision = {v[x] for v in voted}
        source = shortest(usable, jobs, x)
        if source is None:
            # Opposite explanations imply no odd product of any length.
            check(decision == {-1, 1} and t > 0, "missing longer proof")
            counts["unresolved"] += 1
            counts["unresolved_saves"] += row[1] < 0
            counts["unresolved_protects"] += row[1] > 0
            continue
        sign = 1
        for j in source:
            sign *= 1 if 2*jobs[j][3] > jobs[j][2] else -1
        check(decision == {sign} and (t == 0) == (sign > 0), "response")
        leaders = len(voted)
        result.append([i, sign, source, leaders])
        size = "_size_" + str(len(source))
        counts["all"+size] += 1
        counts[("yes" if not t else "no")+size] += 1
        target = bool(events["target"] & (1 << i))
        if target:
            counts["target"+size] += 1
            counts["target_with_multiple"] += leaders > 1
        if t == 0 and unseen:
            counts["fresh"+size] += 1
            if cut is None:
                check(last is not None, "no delivered example")
                possibilities, _ = directions(constraints[:before_last], x)
                lost = len(possibilities) > 1
                check(lost == bool(forks["action"]["omit"] & (1 << i)), "deletion")
                cut = [i, last, int(lost)]
                counts["cuts"] += 1
                counts["cut"+size] += 1
                counts["last_needed"] += lost
                counts["cut_multiple"] += leaders > 1
                counts["cut_target"] += target
                counts["cut_target_last_needed"] += target and lost
    check(evidence["proofs"] == result and evidence["cut"] == cut, (index, "source list"))


def prefixes(groups):
    totals = Counter()
    clashes = []
    for group, entries in groups.values():
        if not entries:
            continue
        j = entries[0][0]
        check(len({(r[0], r[3]) for r in entries}) == 1, "history mismatch")
        yes = [r[1] for r in entries if r[2]]
        no = [r[1] for r in entries if not r[2]]
        totals["groups"] += 1
        totals["positions"] += len(entries)
        if yes and no:
            totals["mixed_groups"] += 1
            totals["necessary_mixed"] += len(no)
            totals["missed_mixed"] += len(yes)
            totals["binary_errors"] += min(len(yes), len(no))
            clashes.append([group, j, yes, no])
        elif yes:
            totals["only_saves_groups"] += 1
            totals["only_saves_positions"] += len(yes)
            totals["missed_unanimous"] += sum(not r[3] for r in entries)
        else:
            totals["only_protects_groups"] += 1
            totals["only_protects_positions"] += len(no)
    check(clashes == list(lines("opposites")), "opposite examples")
    return totals


def room(key, raw, ledger, evidence, counts):
    old = raw["rows"]
    waits = [row[2] for row in old]
    seen = [row[0] for row in old]
    open_jobs = {i for i, row in enumerate(old) if waits[i] and row[1] < 0}
    busy = {i for i, row in enumerate(old) if waits[i] and row[1] > 0}
    # The all-informed actuator waits on all busy jobs and skips all open ones.
    possible = []
    for i in sorted(open_jobs):
        if i-1 in busy and i+1 in busy and seen[i] not in seen[:i] and seen[i] in seen[i+1:]:
            possible.append(i)
    good = bits(possible)
    target = ledger["events"]["target"]
    w, k, base = key[5], key[6], key[7]+key[8]
    moves = (base+(w+k)//2, base+k//2) if open_jobs else (None, None)
    check(evidence["routes"] == [good, *moves], "route and structural bound")
    check(not (target & ~good), "target outside structural conditions")
    if open_jobs:
        improves, harms = moves
        check(12 <= harms < improves <= 19, "paired routes")
        for i in open_jobs:
            check(old[i][4] == old[i][5]+improves and
                  old[i][4]-w//2 == old[i][5]+harms, "joint arrival")
        counts["upstream_with_opportunity"] += 1
    counts["jobs"] += len(open_jobs)
    counts["all_safe_jobs"] += len(open_jobs) if moves[1] not in range(12, 20) else 0
    counts["room_upstream"] += bool(good)
    counts["target_upstream"] += bool(target)
    counts["room_positions"] += len(possible)
    counts["target_positions"] += target.bit_count()
    counts["room_cases"] += 7*bool(good)
    counts["target_cases"] += len(ledger["primary_routes"])


def inspect_witnesses():
    groups = {}
    counts = Counter()
    limits = Counter()
    items = zip(settings(True), lines("held_base"), lines("held_peak"), lines("held_forks"),
                lines("witnesses"), strict=True)
    for index, (key, raw, ledger, forks, evidence) in enumerate(items):
        history(index, key, ledger, forks, evidence, groups, counts)
        room(key, raw, ledger, evidence, limits)
    result = dict(composition=dict(counts), routes=dict(limits), prefixes=dict(prefixes(groups)))
    check(result == load("explanations"), "independent totals")
    return dict(positions=counts["active"], singleton=counts["all_size_1"],
                triple=counts["all_size_3"], opposed=counts["unresolved"],
                mixed=result["prefixes"]["mixed_groups"], opportunities=limits["jobs"])


if __name__ == "__main__":
    print(json.dumps(inspect_witnesses(), sort_keys=True, indent=2))
