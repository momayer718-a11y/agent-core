"""Use only the frozen held history to explain the last competition rule."""

from collections import Counter, defaultdict
import json
from pathlib import Path

from first import compact, pretty, save_once
from ledger import costs, low
from rig import Job, Rig, expand, make_job, mask, note, require


def rows(label):
    with Path("held_" + label + ".jsonl").open(encoding="utf-8") as stream:
        for line in stream:
            yield json.loads(line)


def add_note(bank, index, job, full):
    """Shortest distinct earlier rows for each product and length parity.

    A positive pin is stored as one. The product of two such words is positive
    exactly at the equal positions. The empty product has every bit positive.
    """
    delta = 2*job.air-job.wait
    if not delta:
        return bank
    newer = bank.copy()
    signed = 1 if delta > 0 else -1
    for (odd, pattern), (old_sign, used) in bank.items():
        key = (not odd, full ^ (pattern ^ job.pattern))
        direction = signed * old_sign
        other = newer.get(key)
        if other is not None:
            require(other[0] == direction, "opposite predictions from returned plates")
            if len(other[1]) < len(used)+1:
                continue
        selected = tuple(sorted((*used, index)))
        if other is None or (len(selected), selected) < (len(other[1]), other[1]):
            newer[key] = (direction, selected)
    return newer


def physical_room(old, active):
    """Which positions could meet the pattern conditions with perfect knowledge?"""
    good = set()
    past = set()
    for j, item in enumerate(old):
        if (0 < j < len(old)-1 and item.pattern not in past and item.release < 0 and
                active & (1 << (j-1)) and old[j-1].release > 0 and old[j+1].release > 0 and
                any(other.pattern == item.pattern for other in old[j+1:])):
            good.add(j)
        past.add(item.pattern)
    return sum(1 << j for j in good)


def routes(rig, old, f, counts):
    """Evaluate the opportunity under both timings, including missed chances."""
    possible = physical_room(old, f["old"])
    require(f["target"] & ~possible == 0, "target beyond structural bound")
    saves = defaultdict(int)
    losses = defaultdict(int)
    for j, item in enumerate(old):
        if not (f["opportunity"] >> j) & 1:
            continue
        option = make_job(rig, j, item.pattern, 0)
        counts["jobs"] += 1
        effects = Counter()
        for q in range(12, 20):
            before = costs(item, q)
            after = costs(option, q)
            a, b, c, chain = (x-y for x, y in zip(before, after))
            require(a == rig.w//2 and b == 0 and c == chain, "upstream timing")
            effects[c] += 1
            if c > 0:
                saves[q] |= 1 << j
            if c < 0:
                losses[q] |= 1 << j
        require(effects == {-3: 1, 0: 6, 3: 1}, "route alternatives")
        counts["all_safe_jobs"] += min(effects) >= 0
    if f["opportunity"]:
        require(list(losses.values()) == list(saves.values()) == [f["opportunity"]], "routes vary")
        counts["upstream_with_opportunity"] += 1
    counts["room_upstream"] += bool(possible)
    counts["room_positions"] += possible.bit_count()
    counts["target_upstream"] += bool(f["target"])
    counts["target_positions"] += f["target"].bit_count()
    counts["room_cases"] += bool(possible)*(8-len(losses))
    counts["target_cases"] += bool(f["target"])*(8-len(losses))
    return [possible, next(iter(saves), None), next(iter(losses), None)]


def prefix_groups(groups):
    """Group equal ordered observations, not equipment labels or future outcomes."""
    results = Counter()
    clashes = []
    for prefix, cases in groups.items():
        j, act = cases[0][:2]
        require(all(row[:2] == (j, act) for row in cases), "different action on same prefix")
        plus = [index for _, _, index, useful in cases if useful]
        minus = [index for _, _, index, useful in cases if not useful]
        results["groups"] += 1
        results["positions"] += len(cases)
        if plus and minus:
            results["mixed_groups"] += 1
            results["missed_mixed"] += len(plus)
            results["necessary_mixed"] += len(minus)
            results["binary_errors"] += min(len(plus), len(minus))
            clashes.append(compact([prefix, j, plus, minus]))
        elif plus:
            results["only_saves_groups"] += 1
            results["only_saves_positions"] += len(plus)
            if not act:
                results["missed_unanimous"] += len(plus)
        else:
            results["only_protects_groups"] += 1
            results["only_protects_positions"] += len(minus)
        require(not act or not minus, "upstream risk")
    return results, "".join(clashes)


def histories(index, rig, actual, f, fork, pool, groups, totals):
    """Extend the prefix once per decision. Look up products before admitting this job."""
    arrivals = sorted((64*i + r.known, i) for i, r in enumerate(actual))
    cursor = 0
    prior = (rig.w, rig.r+rig.d)
    full = 2**rig.m-1
    bank = {(False, full): (1, ())}
    before_last = bank
    cut = low(f["first_pattern"] & f["changed"])
    votes = fork["votes"]
    earliest = []
    previous = set()
    cut_info = None
    for j, item in enumerate(actual):
        current = []
        while cursor < len(arrivals) and arrivals[cursor][0] <= 64*j:
            _, t = arrivals[cursor]
            require(t < j, "future job")
            older = actual[t]
            current.append(note(rig.m, older))
            before_last = bank
            bank = add_note(bank, t, older, full)
            cursor += 1
        clue = (prior, tuple(current), item.pattern)
        code = pool.setdefault(clue, len(pool))
        prior = (code, item.wait)
        fresh = item.pattern not in previous
        previous.add(item.pattern)
        if not ((f["old"] >> j) & 1):
            continue
        groups[code].append((j, not item.wait, index, item.release < 0))
        totals["active"] += 1
        prediction = bank.get((True, item.pattern))
        if prediction is None:
            require(item.wait and (votes.get("empty", 0) | votes.get("split", 0)) & (1 << j),
                    "action outside product closure")
            totals["unresolved"] += 1
            totals["unresolved_saves"] += item.release < 0
            totals["unresolved_protects"] += item.release > 0
            continue
        sign, ids = prediction
        length = len(ids)
        require(length % 2 and (item.release < 0) == (sign > 0), "direction")
        key = "yes" if sign > 0 else "no"
        require(bool(votes[key] & (1 << j)) and (sign > 0) == (item.wait == 0), "action")
        leaders = (2**(rig.m+1)) // len(bank)
        require(leaders > 0, "inconsistent bank")
        earliest.append([j, sign, ids, leaders])
        for group in (key, "all"):
            totals[group+"_size_"+str(length)] += 1
        if fresh and sign > 0:
            require(length >= 3, "fresh input already recorded")
            totals["fresh_size_"+str(length)] += 1
        if f["target"] & (1 << j):
            totals["target_size_"+str(length)] += 1
            totals["target_with_multiple"] += leaders > 1
        if j == cut:
            at, winners, _ = fork["markers"]["cut"]
            require(j == at and winners.bit_count() == leaders, "multiplicity")
            lost = (True, item.pattern) not in before_last
            require(lost == bool(fork["action"]["omit"] & (1 << j)), "deletion effect")
            totals["cuts"] += 1
            totals["cut_size_"+str(length)] += 1
            totals["cut_multiple"] += leaders > 1
            totals["last_needed"] += lost
            totals["cut_target"] += bool(f["target"] & (1 << j))
            totals["cut_target_last_needed"] += bool(f["target"] & (1 << j)) and lost
            cut_info = [j, arrivals[cursor-1][1], int(lost)]
    require((cut_info is None) == (cut is None), "unexplained release")
    return earliest, cut_info


def fifth():
    pool = {}
    groups = defaultdict(list)
    hist, path = Counter(), Counter()
    source = []
    cases = zip(rows("base"), rows("peak"), rows("forks"), strict=True)
    for index, (base, peak, fork) in enumerate(cases):
        require(index == peak["index"] == fork["index"], "row index")
        rig = Rig(*base["rig"])
        old = [Job(*item) for item in base["rows"]]
        f = peak["events"]
        actual = expand(rig, f["actual"])
        opportunity = routes(rig, old, f, path)
        proofs, cut = histories(index, rig, actual, f, fork, pool, groups, hist)
        source.append(compact(dict(index=index, cut=cut, proofs=proofs, routes=opportunity)))
    require(len(source) == 1440, "upstream count")
    group_stats, pairs = prefix_groups(groups)
    require(hist["active"] == group_stats["positions"], "history count")
    require(hist["unresolved_saves"] == group_stats["missed_mixed"] +
            group_stats["missed_unanimous"], "missed opportunities")
    return {"explanations.json": pretty(dict(composition=hist, routes=path, prefixes=group_stats)),
            "witnesses.jsonl": "".join(source), "opposites.jsonl": pairs}


if __name__ == "__main__":
    save_once(fifth())
