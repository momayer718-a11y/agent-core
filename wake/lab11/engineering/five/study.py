"""Enumerate local histories and replay paired work until both sides clear."""

from collections import Counter
from itertools import product
import json

from memory import Local, Script, replay_schedule
from mill import lessons, serve, visible

ARMS = ("go", "wait", "erase", "home", "away", "left", "right", "wrong",
        "home_rotate", "away_rotate")
SWAPS = ("away", "left", "right", "wrong", "erase")


def require(ok, why):
    if not ok:
        raise AssertionError(why)


def word(bits):
    return "".join(map(str, bits))


def first_diff(left, right, actions=False):
    witness = None
    for a, b in zip(left, right, strict=True):
        for x, y in zip(a, b, strict=True):
            require(x.at == y.at, "arrival history changed")
            if actions:
                tick = x.at if x.submit != y.submit else None
            else:
                tick = min(x.done, y.done) if x.done != y.done else None
            if tick is not None and (witness is None or tick < witness):
                witness = tick
    return "-" if witness is None else str(witness)


def basic(jobs):
    total = wait = late = worst = 0
    for j in jobs:
        length = j.done-j.at
        wait += j.submit-j.at
        total += length
        late += length > 4
        worst = max(worst, length)
    return total, worst, late, wait


def blank():
    return dict(counts=Counter(), sides=[Counter(), Counter()], action=Counter(),
                effect=Counter(), reasons=Counter())


def evaluate(report, prefix, base, trial, actors):
    n = len(base[0])
    first_act = first_diff(base, trial, True)
    effect = first_diff(base, trial)
    report["action"][first_act] += 1
    report["effect"][effect] += 1
    gains = []
    harmed = False
    both = True
    slower = 0
    for side in (0, 1):
        earlier = base[side]
        later = trial[side]
        require(len(earlier) == len(later) == n and len(prefix[side]) == 2*n, "work count")
        require(len(actors[side].notes) == n, "decision count")
        before, peak0, late0, _ = basic(prefix[side]+earlier)
        after, peak1, late1, wait = basic(prefix[side]+later)
        saved = before-after
        worse = saved < 0 or peak1 > peak0 or late1 > late0
        better = saved > 0 and not worse
        gains.append(saved)
        harmed |= worse
        both &= better
        rise = sum(b.done > a.done for a, b in zip(earlier, later))
        fall = sum(b.done < a.done for a, b in zip(earlier, later))
        slower += rise
        report["sides"][side].update(dict(
            jobs=3*n, service=3*n, total=after, outside=wait, queue=after-wait-3*n,
            worst_sum=peak1, late=late1, slower=rise, faster=fall, saved=saved,
            better=int(better), harmed=int(worse),
            tail_up=int(peak1 > peak0), late_up=int(late1 > late0)))
        for (at, _, w, why), job in zip(actors[side].notes, later, strict=True):
            require(job.at == at <= job.submit <= job.start == job.done-1
                    and job.submit-at == w, "timing")
            report["reasons"][why] += 1
    created = removed = doubled = ties = 0
    for a, b in zip(*trial, strict=True):
        require(a.done <= b.start or b.done <= a.start, "capacity")
        ties += a.at == b.at
        created += a.at != b.at and a.submit == b.submit
        removed += a.at == b.at and a.submit != b.submit
        doubled += a.submit != a.at and b.submit != b.at
    net = sum(gains)
    report["counts"].update(dict(
        runs=1, joint=int(both), harmed=int(harmed), neither=int(not both and not harmed),
        item_safe=int(not slower), joint_safe=int(both and not slower),
        net_gain=int(net > 0), net_but_harm=int(net > 0 and harmed),
        transfer=int(min(gains) < 0 < max(gains) and net <= 0),
        unchanged=int(effect == "-"), never_wait=int(first_act == "-"),
        wait_no_effect=int(first_act != "-" and effect == "-"),
        both_wait=int(doubled > 0), double_windows=doubled,
        arrival_ties=ties, opened=removed, created=created))
    return both, harmed, first_act, effect, net


def compare(book, home, changed, x, y):
    fork = first_diff(home, changed, True)
    diff = first_diff(home, changed)
    book["fork"][fork] += 1
    book["effect"][diff] += 1
    book["counts"].update(dict(
        runs=1, decision_changed=int(fork != "-"), result_changed=int(diff != "-"),
        gained=int(y[0] and not x[0]), lost=int(x[0] and not y[0]),
        kept=int(x[0] and y[0]), neither=int(not x[0] and not y[0]),
        new_harm=int(y[1] and not x[1]), cleared_harm=int(x[1] and not y[1]),
        saved_difference=y[4]-x[4]))
    require(fork != "-" or diff == "-", "effect without a decision change")


def pairs(n):
    patterns = tuple(product((0, 1), repeat=n))
    return product(patterns, patterns, (0, 1))


def donors(book, name, jobs):
    for seq in jobs:
        total, _, late, outside = basic(seq)
        book[name].update(dict(jobs=len(seq), total=total, late=late, outside=outside))


def actor_pair(source, arm, n):
    if arm in ("go", "wait"):
        return tuple(Script([int(arm == "wait")]*n, arm) for _ in range(2))
    return tuple(Local(h) for h in source[arm])


def cohort(n, reset):
    reports = {name: blank() for name in ARMS}
    swaps = {name: dict(counts=Counter(), fork=Counter(), effect=Counter()) for name in SWAPS}
    extra = {name: Counter() for name in ("prefix", "away", "wrong")}
    witnesses = {}
    evidence = {}
    decisions = 0
    for a, b, phase in pairs(n):
        words = (a, b)
        first, source, alternate = lessons(words, reset, phase)
        for key, jobs in zip(("prefix", "away", "wrong", "wrong"), (first, *alternate), strict=True):
            donors(extra, key, jobs)
        source["left"] = source["away"][0], source["home"][1]
        source["right"] = source["home"][0], source["away"][1]
        source["erase"] = ((), ())
        results, scores = {}, {}
        for arm in ARMS[:-2]:
            actors = actor_pair(source, arm, n)
            trial = serve(words, reset, phase, 2*n, n, actors)
            results[arm] = trial
            scores[arm] = evaluate(reports[arm], first, results["go"], trial, actors)
            if arm in source:
                for old, actor in zip(source[arm], actors, strict=True):
                    for at, key, delay, why in actor.notes:
                        observed = (old, at, key)
                        found = evidence.setdefault(observed, (delay, why))
                        require(found == (delay, why), "different action from same local evidence")
                        decisions += 1
        require(results["erase"] == results["go"], "cold-start behavior")
        for label, stable in (("left", 1), ("right", 0)):
            require([j.submit for j in results[label][stable]]
                    == [j.submit for j in results["home"][stable]], "unreplaced peer moved")
        for arm in SWAPS:
            compare(swaps[arm], results["home"], results[arm], scores["home"], scores[arm])
        for arm in ("home", "away"):
            schedule = tuple(replay_schedule(h, n) for h in source[arm])
            for side in (0, 1):
                require(schedule[side] == tuple(j.submit-j.at for j in results[arm][side]),
                        "precomputed budget")
            for shift in range(1, n):
                actors = tuple(Script(seq[-shift:]+seq[:-shift], "shift") for seq in schedule)
                rotated = serve(words, reset, phase, 2*n, n, actors)
                for jobs, seq in zip(rotated, schedule, strict=True):
                    require(sum(j.submit-j.at for j in jobs) == sum(seq), "shift budget")
                evaluate(reports[arm+"_rotate"], first, results["go"], rotated, actors)

        x, y = scores["home"], scores["away"]
        for tag, keep in (("gain", y[0] and not x[0]), ("loss", x[0] and not y[0]),
                          ("harm", x[1]), ("away_harm", y[1]),
                          ("cost_shift", x[4] == 0 and x[1]),
                          ("joint_despite_damage", x[0] and any(
                              j.done > k.done for part, old in zip(results["home"], results["go"])
                              for j, k in zip(part, old)))):
            if keep:
                witnesses.setdefault(tag, [word(a), word(b), phase])
    runs = 2*4**n
    for arm, packet in reports.items():
        check_count = runs*(n-1 if arm.endswith("_rotate") else 1)
        require(packet["counts"]["runs"] == check_count
                and sum(packet["reasons"].values()) == check_count*2*n, "arm denominator")
    return dict(arms=reports, swaps=swaps, first_examples=witnesses, work=extra,
                packets=dict(decisions=decisions, distinct=len(evidence),
                             repeated=decisions-len(evidence), disagreements=0))


def ambiguous(n, reset):
    # Clock phase favors the first side in slot zero. Its direct-machine
    # history cannot show whether a simultaneous second item was present.
    counts = Counter()
    witness = None
    for a, b, phase in pairs(n):
        if phase or a[0] or b[0]:
            continue
        other = (1,)+b[1:]
        histories = []
        costs = []
        for w in (b, other):
            pair = (a, w)
            past = serve(pair, 0, phase, 0, 2*n)
            histories.append(visible(past[0]))
            outcomes = []
            for delay in (0, 1):
                controls = (Script([delay]+[0]*(n-1), "first"), Script([0]*n, "go"))
                suffix = serve(pair, reset, phase, 2*n, n, controls)
                outcomes.append([j[0].done-j[0].at for j in suffix])
            costs.append(outcomes)
        require(histories[0] == histories[1], "alias")
        opposite = (costs[0][1][0] < costs[0][0][0] and costs[1][1][0] > costs[1][0][0])
        counts.update(dict(pairs=1, identical=1, opposite=int(opposite)))
        if witness is None:
            witness = dict(left=word(a), partners=[word(b), word(other)], costs=costs,
                           incoming=histories[0])
    return dict(counts=counts, example=witness)


def run(n):
    return {str(d): dict(cohort=cohort(n, d), twins=ambiguous(n, d)) for d in (0, 3)}


def emit(n):
    print(json.dumps(run(n), sort_keys=True, separators=(",", ":")))
