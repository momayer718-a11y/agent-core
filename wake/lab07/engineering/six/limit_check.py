"""Check the last bound from phases and receipt inequalities.

Only the independent reader and its grid are shared. No calls to the simulator,
projection, decision, scoring or grouping implementations.
"""

from collections import Counter, defaultdict, namedtuple
from math import comb
import json

from reference import demand, load, read_group, records, scenes


Case = namedtuple("Case", "n period w c d p lag plant offset x seat")


def charges(k, x):
    """Durations of the two jobs on the exceptional batch under old behavior."""
    gap = k.w - x - k.offset
    both = k.d + 2 + k.c * (gap == 0)
    warm = k.plant == "heat"
    light = k.plant == "light" and x > 0
    return both + k.w - light - (warm and gap == 1), both - (warm and gap == -1)


def consequence(k):
    """Net times saved per remaining immediate choice, relative to waiting."""
    if k.offset == 0:
        return "protect", [k.w - k.c, -k.c]
    if k.plant == "heat" and k.offset == k.w + 1:
        return "transfer", [k.w, -1]
    return "safe", [k.w, int(k.plant == "heat" and k.offset == 1)]


def receipt(k):
    duration = charges(k, k.x)[0]
    periods = max(1, (duration + k.lag - k.x + k.period - 1) // k.period)
    return k.p + periods if k.p + periods < k.n else None


def signature(k, q):
    # q is a decision after the advance. The first two arrivals give the
    # period. Trial duration minus w gives d+2. The first job then gives c.
    # The one short gap gives p and x. Lag only enters via a delivered row.
    elapsed = charges(k, k.x)[0]
    known = elapsed + k.lag <= (q - k.p) * k.period + k.x
    return (q, k.period, k.w, k.c, k.d, k.p, k.x, (elapsed, k.lag) if known else None)


def unpack(sig):
    q, period, w, c, d, p, x, evidence = sig
    rows = []
    for j in range(q):
        age = (q - j) * period + (x if j == p else 0)
        wait = w if j >= 2 else 0
        cost = wait + d + 2 + (c + j if j < 2 else 0)
        final = [cost, cost]
        if j == p:
            final = [None, None] if evidence is None else [evidence[0], sum(evidence)]
        rows.append([age, wait, wait] + final)
    return [w, rows]


def stop_times(k):
    if not k.x or k.p == k.n - 1:
        return [None] * 3
    u = k.w - k.x
    extra = charges(k, k.x)[0] - k.w - k.d - 2
    demand(-1 <= u <= k.w, "registered phases")
    positive = extra > 0 and u != 0
    negative = extra < 0
    t = receipt(k)
    return [k.p + 1, t if positive or (negative and u == 0) else None,
            t if positive or (negative and u not in (-1, 1)) else None]


def scan():
    counts = Counter()
    table = defaultdict(Counter)
    groups = defaultdict(set)
    banned = set()
    restricted_bans = set()
    for key, old, actions in zip(scenes(True), read_group("field", True),
                                 read_group("checked", True), strict=True):
        k = Case(*key)
        demand(old["scene"] == actions["scene"] == list(k), "grid")
        counts["total"] += 1
        initial, special = charges(k, 0), charges(k, k.x)
        natural = [a-b for a, b in zip(initial, special)]
        demand(natural == [row[0] for row in old["natural"]], "natural cost")
        label, gain = consequence(k)
        demand([g * (k.n-1-k.p) for g in gain] == [r[0] for r in old["release"]], "suffix")
        for rule, t in zip(("calendar", "cautious", "relaxed"), stop_times(k)):
            arm = actions["arms"][rule + "_actual"]
            demand(arm[2] == t, "release date")
            if t is None:
                continue
            demand([(k.n-t)*v for v in gain] == [r[0] for r in arm[3]], "saved after stop")
            paid = min(natural) < 0
            cost = "paid" if paid else "free"
            table[rule][cost + ("_safe" if label == "safe" else "_hurt")] += 1
            if rule == "cautious":
                demand(label == "safe", "unsafe cautious outcome")
                if paid:
                    demand(k.w-k.x == k.offset == 1, "collision site")
                else:
                    demand(k.w == k.x and k.plant == "light" and k.offset, "free site")
                table["cautious_by_site"][cost + "_" + k.plant + "_" +
                                          (str(k.offset) if k.offset <= 1 else "w+1")] += 1
        if not k.x:
            counts["no_early"] += 1
            continue
        if k.p + 1 == k.n:
            counts["no_next"] += 1
            continue
        counts["eligible"] += 1
        counts[label] += 1
        groups[signature(k, k.n-1)].add(k)
        if label != "safe":
            for q in range(k.p+1, k.n):
                banned.add(signature(k, q))
                if k.plant != "light":
                    restricted_bans.add(signature(k, q))
    return counts, table, groups, banned, restricted_bans


def earliest(k, excluded):
    return next((q for q in range(k.p+1, k.n) if signature(k, q) not in excluded), None)


def harmful_twin(k, q):
    """Construct a registered harmful explanation unless the view proves safety."""
    u = k.w - k.x
    visible = signature(k, q)[-1]
    if visible is None:
        return k._replace(plant="plain", offset=0, lag=31)
    change = visible[0] - k.w - k.d - 2
    if change > 0:
        return k if u == 0 else None
    if change < 0:
        return k._replace(plant="light", offset=0) if u != 0 else None
    if u == 0:
        return k._replace(plant="heat", offset=k.w+1)
    return k._replace(plant="plain", offset=0)


def witness_check(groups, banned):
    active = set().union(*groups.values())
    tally = Counter()
    for k in active:
        for q in range(k.p+1, k.n):
            sig = signature(k, q)
            other = harmful_twin(k, q)
            demand((other is not None) == (sig in banned), "constructive limit")
            if other is None:
                tally["only_safe"] += 1
            else:
                demand(other in active and consequence(other)[0] != "safe", "registered risk")
                demand(signature(other, q) == sig, "different evidence")
                demand(all(signature(other, i) == signature(k, i) for i in range(k.p+1, q)),
                       "different earlier evidence")
                tally["with_harmful_explanation"] += 1
    return tally


def partition(groups, counts, banned):
    free = Counter()
    remaining = dict(groups)
    for block in records("classes"):
        first = Case(*block["cases"][0][0])
        sig = signature(first, first.n-1)
        members = remaining.pop(sig)
        demand(block["signal"] == unpack(sig), "terminal view")
        demand(len(block["cases"]) == len(members), "class size")
        demand(members == {Case(*row[0]) for row in block["cases"]}, "membership")
        cats = Counter(consequence(k)[0] for k in members)
        safe, bad = cats["safe"], cats["protect"] + cats["transfer"]
        if not bad:
            all_free = all(min(a-b for a, b in zip(charges(k, 0), charges(k, k.x))) >= 0
                           for k in members)
            if all_free:
                free["whole_groups"] += 1
                free["sites"] += len(members)
                for k in members:
                    bound = k._replace(offset=0)
                    demand(k.w == k.x and k.plant == "light", "free class")
                    demand(charges(bound, bound.x)[0] > charges(bound, 0)[0], "paired collision")
                    free["matched_protection_costly"] += 1
        counts["terminal_groups"] += 1
        counts["mixed_groups"] += min(safe, bad) > 0
        counts["mixed_cases"] += len(members) if min(safe, bad) > 0 else 0
        counts["unavoidable_binary_errors"] += min(safe, bad)
        counts["all_safe_groups"] += not bad
        counts["max_safe_releases"] += 0 if bad else safe
        if not cats["protect"]:
            counts["personal_max_no_own_harm"] += len(members)
            counts["personal_would_transfer"] += cats["transfer"]
            counts["additional_safe_but_ambiguous_peer"] += safe if cats["transfer"] else 0
        for key, *fields in block["cases"]:
            k = Case(*key)
            allowed = earliest(k, banned)
            _, careful, loose = stop_times(k)
            label, gain = consequence(k)
            demand(fields == [label, gain, allowed, careful, loose], "individual bound")
            demand((allowed is None) == bool(bad), "terminal sufficiency")
            if allowed is not None:
                counts["first_certificate_delay_" + str(allowed-k.p)] += 1
            counts["cautious_different_time"] += careful != allowed
            counts["cautious_missed_safe"] += allowed is not None and careful is None
            counts["cautious_outside_certificate"] += careful is not None and allowed is None
            extra = loose is not None and allowed is None
            counts["relaxed_outside_certificate"] += extra
            counts["relaxed_outside_with_harm"] += extra and label != "safe"
    demand(not remaining, "missing class")
    return free


def contrasts(banned, restricted_bans):
    counts = Counter()
    available = {}
    for key in scenes(True):
        k = Case(*key)
        if k.offset != 1:
            continue
        counts["pairs"] += 1
        baseline = k._replace(offset=0)
        free = all(all(a <= b for a, b in zip(charges(t, t.x), charges(t, 0)))
                   for t in (k, baseline))
        first = next((q for q in range(k.p+1, k.n)
                      if signature(k, q) != signature(baseline, q)), None)
        if free and first is not None:
            demand(k.plant == "heat" and k.w-k.x == 2, "clean contrast condition")
            available[k] = first
            counts["free_splits"] += 1
    for example in records("aliases"):
        k = Case(*example["benefit"])
        q = available.pop(k)
        b = k._replace(offset=0)
        light = b._replace(plant="light")
        cost = k.d + 2 + k.w
        seen = receipt(b) is not None and receipt(b) <= q
        gain = [k.w, 1]
        loss = [k.c - k.w, k.c]
        demand(charges(k, k.x)[0] == charges(light, light.x)[0] == cost-1, "fast time")
        demand(charges(k, 0)[0] == charges(light, 0)[0] == cost, "ordinary jobs")
        demand(consequence(k)[1] == gain and consequence(light)[1] == [-v for v in loss],
               "opposite consequences")
        demand(all(signature(k, t) == signature(light, t) for t in range(k.p+1, k.n)), "alias")
        demand(earliest(k, restricted_bans) == q and earliest(k, banned) is None, "scope")
        demand(stop_times(k)[2] == stop_times(light)[2] == q, "linked first stop")
        demand(example == dict(benefit=list(k), counterexample=list(light), certain=False,
                               equal=True, restricted=True, stops=[q, q],
                               free_pair_first=[q, k.p, 3, cost if seen else None, cost-1],
                               per_release=[gain, [-v for v in loss]]), "matched ledger")
        counts.update(["matched", "actual_free_hits", "simultaneous_wrong_release",
                       "safe_without_light", "equal_all_views", "identical_physical_stream"])
        counts["safe_across_plants"] += 0
        for j, role in enumerate(("holder", "peer")):
            counts["last_loss_" + role] += loss[j]
            counts["actual_gain_" + role] += (k.n-q) * gain[j]
            counts["actual_loss_" + role] += (k.n-q) * loss[j]
    demand(not available, "unmatched opportunity")
    return counts


def neighbors():
    counts = Counter()
    targets = {Case(*k) for k in scenes(True)
               if k[7:9] == ("heat", -3) and k[9] and k[5]+1 < k[0]}
    for row in records("neighbors"):
        far = Case(*row["far"])
        targets.remove(far)
        near = far._replace(offset=far.w+1)
        n = far.n - far.p - 1
        w = far.w
        demand(row == dict(far=list(far), near=list(near), positions=n,
                           full_stop=[[w, 0], [w, -1]]), "neighbor ledger")
        demand(charges(far, far.x)[0] == charges(near, near.x)[0], "equal starting state")
        for wait in (0, w):
            gaps = [wait - k.offset for k in (far, near)]
            demand(all(g not in (0, 1) for g in gaps), "self unchanged")
            demand([g == -1 for g in gaps] == [False, wait == w], "peer warmth")
        counts["pairs"] += 1
        counts["suffix_positions"] += n
        counts["action_checks"] += 2*n
        for released in range(n+1):
            counts["action_strings"] += comb(n, released)
            if released:
                counts["strings_harming_one_peer"] += comb(n, released)
    demand(not targets, "missing neighbor")
    return counts


def check_limits():
    counts, table, groups, banned, limited = scan()
    risks = witness_check(groups, banned)
    free = partition(groups, counts, banned)
    result = dict(classes=dict(counts), primary=dict(contrasts(banned, limited)),
                  transfer=dict(neighbors()))
    demand(result == load("bounds"), "closed form counts")
    return dict(reproduced=result, stopped_by_actual_natural_cost=table,
                post_advance_decisions_while_keeping=risks,
                safe_classes_without_natural_loss=free)


if __name__ == "__main__":
    print(json.dumps(check_limits(), indent=2, sort_keys=True))
