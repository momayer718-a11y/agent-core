"""Independent checks of the released ledgers. Only the standard library is used.

All trajectories are checked by induction against the supplied action strings.
The reference uses calendar strings and per-item durations, a separate decision
test, and direct scoring of rotated sets of waits. No field module is imported.
"""

from collections import Counter, defaultdict
from functools import lru_cache
from itertools import product
import json
from pathlib import Path


def ensure(test, msg):
    if not test:
        raise AssertionError(msg)


def source(name):
    return Path(name).read_text(encoding="utf-8")


def read(name):
    return json.loads(source(name + ".json"))


def universe(test):
    if test:
        for x, y, c in product(range(16), range(16), (3, 5)):
            for s, j in [(-1, -1), (0, 4), (0, 7), (1, 4), (1, 7)]:
                yield (24, x, y, c, s, j), None
    else:
        for c in range(2, 5):
            for limit in range(5, 9):
                for k in range(-1, 8):
                    yield (20, 0, 0, c, k // 4, k % 4 if k >= 0 else -1), limit


def calendar(n, word):
    sequence = (format(word, "04b")[::-1] * ((n + 3) // 4))[:n]
    return tuple(t + int(bit) * 3 for t, bit in zip(range(0, 12 * n, 12), sequence))


def schedule(n, masks):
    actions = [tuple(map(int, format(m, "0" + str(n) + "b")[::-1])) for m in masks]
    ensure(len(actions) == 2 and all(len(a) == n and a[0] == 0 for a in actions), "mask")
    return actions


def durations(scene, press, times, actions):
    n, a, b, c, s, j = scene
    costs = [[2 + h + int((side, i) == (s, j)) for i, h in enumerate(action)]
             for side, action in enumerate(actions)]
    moments = [set(t + (h if press else 0) for t, h in zip(ts, hs))
               for ts, hs in zip(times, actions)]
    collisions = moments[0] & moments[1]
    for side, arrivals in enumerate(times):
        for i, t in enumerate(arrivals):
            if t + (actions[side][i] if press else 0) in collisions:
                costs[side][i] += c
            ensure(costs[side][i] >= 2 + actions[side][i], "service")
            if i + 1 < n:
                ensure(t + costs[side][i] <= arrivals[i + 1], "next observation")
    return costs


def decisions(label, limit, times, actions, costs, edit=None, histories=None, press=False):
    # Rebuild prefixes without calling the observers. For an edited prefix,
    # keep the receipts before and after the cut in independent state.
    n = len(times[0])
    for s in (0, 1):
        ts, acts, ds = times[s], actions[s], costs[s]
        extras = [d - h - 2 for d, h in zip(ds, acts)]
        seen = []
        state = 0
        flips = 0
        now = defaultdict(list)
        later = defaultdict(list)
        all_now = set()
        for i in range(n):
            if isinstance(edit, tuple) and edit == (s, i):
                # Re-read the altered past once and reuse that state thereafter.
                state = flips = 0
                now.clear()
                later.clear()
                all_now.clear()
                for j in range(i):
                    group = ts[j] - ts[j-1] if j and label == "gap" else None
                    (later if acts[j] else now)[group].append(acts[j] + 2)
                    if not acts[j]:
                        all_now.add(2)
            group = ts[i] - ts[i-1] if i and label == "gap" else None
            if label in ("clear", "carry"):
                expected = flips % 2 if label == "clear" else (state // limit) % 2
            else:
                eligible = len(all_now) > 1 and bool(now[group])
                expected = int(eligible and all(u > v for u in now[group]
                                                for v in later[group] + [3]))
            ensure(expected == acts[i], (label, edit, s, i, "local choice"))
            if histories is not None and i:
                key = (ts[i], tuple(seen))
                table = histories.setdefault(key, [0, 0, expected])
                ensure(table[2] == expected, "local determinism")
                target = int(press and ts[i] == times[1-s][i] and actions[1-s][i] == 0)
                table[target] += 1
            if histories is not None:
                seen.append((ts[i], acts[i], ts[i] + ds[i]))
            extra = extras[i]
            if edit == "lag":
                extra = extras[i-1] if i else 0
            elif isinstance(edit, list) and edit == [s, i]:
                extra -= 1
            paid = 2 + acts[i] + extra
            if acts[i] and edit in ("fast", "slow"):
                paid = 3 if edit == "fast" else min(now[group]) + 1
            if label in ("clear", "carry"):
                state += extra
                if label == "clear" and state >= limit:
                    state = 0
                    flips += 1
            else:
                (later if acts[i] else now)[group].append(paid)
                if not acts[i]:
                    all_now.add(paid)


def stats(pair):
    return [[sum(x), max(x), len([v for v in x if v >= 6])] for x in pair]


def classify(before, after):
    better = all(old[0] > new[0] and old[1] >= new[1] and old[2] >= new[2]
                 for old, new in zip(before, after))
    harmed = any(y > x for old, new in zip(before, after) for x, y in zip(old, new))
    return int(better), int(harmed)


def first_events(press, times, actions, base, costs):
    bits = dict(act=None, completion=None, split=None, aligned=None,
                effective=None, harm=None, gain=None)
    for i, (x, y) in enumerate(zip(*actions)):
        def tag(label, value):
            if bits[label] is None:
                bits[label] = value
        if x + y:
            tag("act", i)
        if x != y:
            tag("split", i)
            if times[0][i] == times[1][i]:
                tag("aligned", i)
                if press:
                    tag("effective", i)
        for s in sorted((0, 1), key=lambda s: times[s][i]):
            if base[s][i] != costs[s][i]:
                tag("completion", i)
                tag("harm" if costs[s][i] > base[s][i] else "gain", "AB"[s] + f"{i:02d}")
    return bits

def shift_lists(action):
    # Move the last entry to the first editable slot. Keep multiplicities.
    current = list(action[1:])
    groups = []
    for i in range(len(current)):
        groups.append(frozenset(k for k, v in enumerate(current, 1) if v))
        current.insert(0, current.pop())
    return groups


@lru_cache(maxsize=4096)
def direct_quota(scene_shape, press, left, right):
    """Direct time comparisons on shifted sets, without packed bit arithmetic."""
    n, meeting, c, side, j = scene_shape
    initial = [[2 + c * (i in meeting) + int((s, i) == (side, j)) for i in range(n)]
               for s in (0, 1)]
    base = stats(initial)
    x, y = shift_lists(left), shift_lists(right)
    answers = {}
    for p, q in product(set(x), set(y)):
        if not press or not (p ^ q) & meeting:
            answers[p, q] = 0
            continue
        trial = [list(a) for a in initial]
        for s, held in enumerate((p, q)):
            for i in held:
                trial[s][i] += 1
        for i in (p ^ q) & meeting:
            trial[0][i] -= c
            trial[1][i] -= c
        answers[p, q] = classify(base, stats(trial))[0]
    common = [answers[r] for r in zip(x, y)]
    independent = sum(answers[pair] for pair in product(x, y))
    return int("".join(map(str, reversed(common))), 2), independent


def outcome(base, trial, acts):
    before, after = stats(base), stats(trial)
    won, hurt = classify(before, after)
    c = Counter(runs=1, joint=won, hurt=hurt, jobs=sum(map(len, base)))
    c["outside"] = sum(map(sum, acts))
    c["service"] = 2 * c["jobs"]
    c["queue"] = sum(map(sum, trial)) - c["outside"] - c["service"]
    c["old_queue"] = sum(map(sum, base)) - c["service"]
    diff = [b - a for old, new in zip(base, trial) for b, a in zip(old, new)]
    c["net"] = sum(diff)
    c["lost"] = sum(-x for x in diff if x < 0)
    c["saved"] = sum(x for x in diff if x > 0)
    c["slower_jobs"] = sum(x < 0 for x in diff)
    c["faster_jobs"] = sum(x > 0 for x in diff)
    c["unchanged_jobs"] = diff.count(0)
    c["no_slower"] = int(min(diff) >= 0)
    c["all_same"] = int(not any(diff))
    c["joint_with_slower"] = int(won and min(diff) < 0)
    c["joint_no_slower"] = int(won and min(diff) >= 0)
    c["net_positive_hurt"] = int(c["net"] > 0 and hurt)
    c["totals_both_down"] = int(all(b[0] > t[0] for b, t in zip(before, after)))
    c["worse_tail"] = int(any(b[1] < t[1] for b, t in zip(before, after)))
    c["more_late"] = int(any(b[2] < t[2] for b, t in zip(before, after)))
    c["door_shift"] = int(c["queue"] < c["old_queue"] and c["net"] == 0)
    c["zero_with_trade"] = int(c["net"] == 0 and any(diff))
    c["queue_down_no_net"] = int(c["queue"] < c["old_queue"] and c["net"] <= 0)
    c["neutral_pair"] = int(not won and not hurt)
    c["helpful_waits"] = sum(h == 1 and d > 0 for h, d in zip(acts[0]+acts[1], diff))
    c["costly_waits"] = c["outside"] - c["helpful_waits"]
    return c


def history_counts(history):
    return dict(groups=len(history), decisions=sum(i+j for i,j,choice in history.values()),
                conflict_groups=sum(bool(i and j) for i,j,choice in history.values()),
                conflict_points=sum(i+j for i,j,choice in history.values() if i and j),
                lower_bound=sum(min(i,j) for i,j,choice in history.values()),
                actual_errors=sum(i if choice else j for i,j,choice in history.values()),
                always_now_errors=sum(j for i,j,choice in history.values()))


def subset(computed, public):
    for k, v in computed.items():
        ensure(public[k] == v, (k, v, public[k]))


def ledgers(tag, world):
    return [json.loads(x) for x in source(tag + "_" + world + ".jsonl").splitlines()]


def compare_pair(scene, times, rows):
    actions = [schedule(scene[0], row["actions"]) for row in rows]
    costs = [durations(scene, k == 0, times, values) for k, values in enumerate(actions)]
    target = None
    for i in range(1, scene[0]):
        if times[0][i] != times[1][i]:
            continue
        if any(sum(a[i] for a in act) != 1 for act in actions):
            continue
        s = actions[0][0][i] ^ 1
        if actions[1][s][i] == 0:
            continue
        if (actions[0][s][:i], costs[0][s][:i]) != (actions[1][s][:i], costs[1][s][:i]):
            continue
        target = [i, s]
        for k in range(2):
            changed = list(actions[k])
            own = list(changed[s])
            own[i] = 0
            changed[s] = tuple(own)
            alt = durations(scene, k == 0, times, changed)
            target.append([alt[z][i] - costs[k][z][i] for z in (s, 1 - s)])
        break
    ensure(all(row["opposite"] == target for row in rows), "earliest paired contrast")
    return int(target is not None)


def check_row(tag, world, row, scene, limit, times, details, totals, history):
    label = tag.rsplit("_", 1)[-1]
    press = world == "press"
    n, a, b, c, s, j = scene
    ensure((tuple(row["scene"]), row["limit"]) == (scene, limit), "grid")
    now = [(0,) * n] * 2
    fixed = [(0,) + (1,) * (n-1)] * 2
    base = durations(scene, press, times, now)
    acts = schedule(n, row["actions"])
    costs = durations(scene, press, times, acts)
    decisions(label, limit, times, acts, costs, histories=history, press=press)
    before, after = stats(base), stats(costs)
    joint, hurt = classify(before, after)
    ensure(before == row["baseline"] and after == row["outcome"], "service clock")
    ensure((joint, hurt) == (row["joint"], row["hurt"]), "case outcome")
    first = first_events(press, times, acts, base, costs)
    ensure(first == row["first"], "first change")
    lag = schedule(n, row["lag"])
    delayed = durations(scene, press, times, lag)
    decisions(label, limit, times, lag, delayed, "lag")
    totals["main"].update(outcome(base, costs, acts))
    totals["fixed"].update(outcome(base, durations(scene, press, times, fixed), fixed))
    totals["now"].update(outcome(base, base, now))
    totals["lag"].update(outcome(base, delayed, lag))
    meetings = frozenset(i for i, (x, y) in enumerate(zip(*times)) if x == y)
    common, independent = direct_quota((n, meetings, c, s, j), press, *acts)
    ensure(list(row["shift"]) == [common, independent], "rotation outcomes")
    details["scenes"] += 1
    details["jobs"] += 2 * n
    details["joint"] += joint
    details["hurt"] += hurt
    details["same"] += costs == base
    details["common"] += common.bit_count()
    details["independent"] += independent
    details["rotation_pairs"] += (n - 1) ** 2
    details["replays"] += 2
    cut = first["act"]
    edits = [z for z in (0, 1) if cut is not None and acts[z][cut]]
    ensure([r[0] for r in row["copies"]] == edits, "replacement denominator")
    for z, index, x, y, won in row["copies"]:
        alternative = schedule(n, [x, y])
        result = durations(scene, press, times, alternative)
        ensure(index == cut and all(x[:cut] == y[:cut] for x,y in zip(acts, alternative)),
               "copy prefix")
        decisions(label, limit, times, alternative, result, (z, index))
        ensure(classify(before, stats(result))[0] == won, "copy result")
        details["replays"] += 1
        details["replaced"] += 1
    if not tag.startswith("held_") and s >= 0:
        x, y, won = row["chip"]
        edited = schedule(n, [x, y])
        result = durations(scene, press, times, edited)
        decisions(label, limit, times, edited, result, [s, j])
        ensure(classify(before, stats(result))[0] == won, "single erased delay")
        details["replays"] += 1
        details["erased_delay"] += 1
    else:
        ensure(row["chip"] is None, "no delay replacement")
    return acts, costs


def study_audit(tag):
    held = tag.startswith("held_")
    report = read(tag)
    result = {}
    areas = ("press", "meter")
    runs = {w: ledgers(tag, w) for w in areas}
    opposite = 0
    for (scene, limit), x, y in zip(universe(held), *runs.values(), strict=True):
        times = [calendar(scene[0], k) for k in scene[1:3]]
        opposite += compare_pair(scene, times, (x, y))
        ensure(x["baseline"] == y["baseline"], "paired base")
    ensure(opposite == report["paired"]["opposite"], "pair totals")
    result["opposite"] = opposite
    for w in areas:
        history = {} if held else None
        details = Counter()
        totals = defaultdict(Counter)
        reflection = {}
        for (scene, limit), row in zip(universe(held), runs[w], strict=True):
            n, a, b, c, s, j = scene
            times = [calendar(n, a), calendar(n, b)]
            check_row(tag, w, row, scene, limit, times, details, totals, history)
            reflection[scene, limit] = row
        for (scene, limit), row in reflection.items():
            n, a, b, c, s, j = scene
            other = reflection[(n, b, a, c, -1 if s == -1 else 1-s, j), limit]
            for key in ("actions", "outcome", "baseline", "lag"):
                ensure(row[key][::-1] == other[key], "mirror")
            ensure(row["shift"] == other["shift"], "mirrored rotations")
        for k, aggregate in totals.items():
            subset(aggregate, report[w]["arms"][k])
        ensure(report[w]["arms"]["erase"] == report[w]["arms"]["now"], "erasure")
        rotation = report[w]["rotations"]
        ensure(rotation["common_wins"] == details["common"]
               and rotation["independent_wins"] == details["independent"], "rotation totals")
        if held:
            counts = history_counts(history)
            ensure(counts == read("held_comparison")[tag + "_" + w]["history"], "history groups")
            details["history_groups"] = len(history)
            details["error_bound"] = counts["lower_bound"]
            del history
            cross_checks(tag, w, runs[w])
        result[w] = details
    return result


def marginal(scene, press, times, actions, s, i):
    if not press or times[0][i] != times[1][i]:
        return [-1, 0]
    benefit = scene[3] * (1 - 2 * actions[1-s][i])
    return [benefit - 1, benefit]


def changed_return(ts, acts, ds, p, q, substitute):
    # Evaluate independent prefix tests of strict separation, marking just p.
    for i in range(p+1, q+1):
        now = {ds[k] for k in range(i) if not acts[k]}
        group = [k for k in range(1, i) if ts[k] - ts[k-1] == ts[i] - ts[i-1]]
        upper = [ds[k] for k in group if not acts[k]]
        lower = [substitute if k == p else ds[k] for k in group if acts[k]]
        value = int(len(now) > 1 and bool(upper) and min(upper) > max(lower + [3]))
        if i < q:
            ensure(acts[i] == value, "premature effect")
    return value



def cross_checks(tag, w, rows):
    """Recount all held time bands and strata using direct marginal changes."""
    external = read("held_comparison")[tag + "_" + w]
    sections = defaultdict(Counter)
    bands = [Counter() for _ in range(3)]
    for row in rows:
        scene = row["scene"]
        n, a, b, c, s, j = scene
        ts = [calendar(n, a), calendar(n, b)]
        actions = schedule(n, row["actions"])
        counts = Counter()
        for side in range(2):
            past = []
            for i in range(1, n):
                interval = ts[side][i] - ts[side][i-1] if tag == "held_gap" else None
                advantage = marginal(scene, w == "press", ts, actions, side, i)[0]
                waited = actions[side][i]
                bin_ = 0 if i <= 7 else 1 if i <= 15 else 2
                for stats_ in (bands[bin_], counts):
                    stats_["decisions"] += 1
                    stats_["prefer_wait"] += advantage > 0
                    stats_["missed"] += not waited and advantage > 0
                    stats_["immediate_right"] += not waited and advantage < 0
                    stats_["waits"] += waited
                    stats_["right_waits"] += waited and advantage > 0
                    stats_["wrong_waits"] += waited and advantage < 0
                    stats_["errors"] += waited != (advantage > 0)
                    if waited:
                        prefix = "repeat" if interval in past else "probe"
                        stats_[prefix] += 1
                        stats_[prefix + "_help"] += advantage > 0
                        stats_[prefix + "_harm"] += advantage < 0
                if waited:
                    past.append(interval)
        counts["runs"] = 1
        counts["joint"], counts["hurt"] = row["joint"], row["hurt"]
        counts["common_wins"] = bin(row["shift"][0]).count("1")
        counts["independent_wins"] = row["shift"][1]
        counts["natural_only_pairs"] = (n-1-counts["common_wins"]) if row["joint"] else 0
        counts["shift_only_pairs"] = counts["common_wins"] if not row["joint"] else 0
        counts["any_probe"] = int(counts["probe"] > 0)
        counts["any_repeat"] = int(counts["repeat"] > 0)
        counts["any_failed_repeat"] = int(counts["repeat_harm"] > 0)
        counts["any_good_repeat"] = int(counts["repeat_help"] > 0)
        counts["good_and_bad_wait"] = int(0 < counts["right_waits"] < counts["waits"])
        overlap = len(set(ts[0]).intersection(ts[1]))
        sections["all"].update(counts)
        sections["quiet" if s < 0 else "shock"].update(counts)
        sections[f"meet_{overlap}"].update(counts)
        if 0 < overlap < n:
            sections["partial"].update(counts)
            if s < 0:
                sections["quiet_partial"].update(counts)
        if s < 0 and a == b:
            sections["twins"].update(counts)
    ensure(dict(sections) == external["strata"] and bands == external["periods"], "time and overlap")


def last_audit():
    report = read("last")
    result = {}
    matches = defaultdict(dict)
    for w in ("press", "meter"):
        press = w == "press"
        counts = Counter()
        by_origin = defaultdict(Counter)
        full = defaultdict(Counter)
        pairs = defaultdict(Counter)
        for (scene, unused), row, final in zip(universe(True), ledgers("held_gap", w),
                                               ledgers("last", w), strict=True):
            n, a, b, c, side, j = scene
            times = [calendar(n, a), calendar(n, b)]
            acts = schedule(n, row["actions"])
            base = durations(scene, press, times, [(0,) * n] * 2)
            costs = durations(scene, press, times, acts)
            ensure(list(scene) == final["scene"], "substitution order")
            events = []
            for s, ts in enumerate(times):
                gaps = [v-u for u, v in zip(ts, ts[1:])]
                for g in sorted(set(gaps)):
                    positions = [k+1 for k, v in enumerate(gaps) if v == g]
                    p = next((k for k in positions if acts[s][k]), None)
                    if p is None:
                        counts["untried_groups"] += 1
                        continue
                    after = [k for k in positions if k > p]
                    q = min(after) if after else None
                    m = min(costs[s][k] for k in positions if k < p)
                    d = costs[s][p]
                    pay = marginal(scene, press, times, acts, s, p)
                    origin = ("real" if pay[0] > 0 else "false") if d < m else (
                        "hidden" if pay[0] > 0 else "slow")
                    detail = by_origin[origin]
                    detail["probes"] += 1
                    counts["probes"] += 1
                    counts["effective"] += pay[0] > 0
                    counts["apparent"] += d < m
                    counts["apparent_off_calendar"] += d < m and times[0][p] != times[1][p]
                    counts["apparent_on_calendar"] += d < m and times[0][p] == times[1][p]
                    item = [s, g, p, m, d, pay, q]
                    if q is None:
                        counts["censored"] += 1
                        detail["censored"] += 1
                        events.append(item + [None] * 4)
                        continue
                    h = acts[s][q]
                    quick = changed_return(ts, acts[s], costs[s], p, q, 3)
                    slow = changed_return(ts, acts[s], costs[s], p, q, m+1)
                    effect = marginal(scene, press, times, acts, s, q)
                    item += [h, quick, slow, effect]
                    events.append(item)
                    counts["followed"] += 1
                    counts["fast_only_wait"] += quick == 1 and slow == 0
                    counts["prediction_errors"] += h != int(d < m) or quick != 1 or slow != 0
                    counts["different_peer_finish"] += quick != slow and effect[1] != 0
                    counts["different_own_finish"] += quick != slow and effect[0] != 0
                    detail["followed"] += 1
                    detail["natural_repeat"] += h
                    detail["beneficial_repeat"] += h and effect[0] > 0
                    detail["harmful_repeat"] += h and effect[0] < 0
                    detail["missed_repeat"] += not h and effect[0] > 0
                    detail["correct_stop"] += not h and effect[0] < 0
                    detail["fast_over_slow_self_saved"] += (quick-slow) * effect[0]
                    detail["fast_over_slow_peer_saved"] += (quick-slow) * effect[1]
                    if d < m and side == -1:
                        history = tuple((ts[k], acts[s][k], costs[s][k]+ts[k]) for k in range(q))
                        key = (q, p, c, (a, b)[s], ts[q], history)
                        tag = w + ("_wait" if effect[0] > 0 else "_now")
                        matches[key].setdefault(tag, [list(scene), s, row["actions"], item])
            ensure(sorted(events) == sorted(final["probes"]), "probe details")
            for arm in ("fast", "slow"):
                x, y, won, hurt = final[arm]
                ctrl = schedule(n, (x, y))
                values = durations(scene, press, times, ctrl)
                decisions("gap", None, times, ctrl, values, arm)
                ensure(classify(stats(base), stats(values)) == (won, hurt), "full substitution")
                full[arm].update(outcome(base, values, ctrl))
                d = pairs[arm]
                d["scenes"] += 1
                d["actual_only"] += row["joint"] and not won
                d["copy_only"] += won and not row["joint"]
                d["both"] += row["joint"] and won
                d["neither"] += not row["joint"] and not won
                d["different_actions"] += ctrl != acts
                d["actual_hurt_only"] += row["hurt"] and not hurt
                d["copy_hurt_only"] += hurt and not row["hurt"]
        ensure(counts == report[w]["probes"], "probe summary")
        ensure(dict(by_origin) == report[w]["origin"], "probe origin")
        ensure(dict(pairs) == report[w]["paired"], "full copy pairs")
        for k, aggregate in full.items():
            subset(aggregate, report[w]["full"][k])
        result[w] = dict(probes=counts["probes"], followed=counts["followed"],
                         copies=full["fast"]["runs"] + full["slow"]["runs"],
                         quick_joint=full["fast"]["joint"], slow_joint=full["slow"]["joint"])
    ensure(len(matches) == report["matches"]["eligible_keys"], "eligible keys")
    for key, k in (("within", "press_now"), ("cross", "meter_now")):
        group = [candidate for candidate, x in matches.items() if "press_wait" in x and k in x]
        sample = report["matches"][key]
        ensure(len(group) == sample["groups"], "opposing contexts")
        if group:
            first = min(group)
            ex = sample["example"]
            ensure(json.loads(json.dumps(first)) == ex["key"]
                   and matches[first]["press_wait"] == ex["wait"]
                   and matches[first][k] == ex["now"], "opposing example")
        result[key] = len(group)
    return result


def reference():
    record = {tag: study_audit(tag) for tag in ("clear", "carry", "pool", "gap",
                                                "held_pool", "held_gap")}
    record["substitution"] = last_audit()
    return record


if __name__ == "__main__":
    print(json.dumps(reference(), indent=2, sort_keys=True))
