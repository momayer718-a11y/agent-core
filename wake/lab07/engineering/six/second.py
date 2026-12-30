"""Actions under identical physical conditions and one altered local receipt."""

from collections import Counter, defaultdict

from first import groups, line, pretty, primary, record_once
from respond import calendar, speed
from score import count, difference, safe
from world import check, development, encoded, expand, kept, play, view_at


def change_memory(scene, mode):
    """Change the holder's event receipt only, never its physical costs."""
    if mode == "actual":
        return None
    s, p = scene.side, scene.event
    if mode == "swap":
        check(scene.shift in (0, 1), "undefined swap")
        other = kept(scene._replace(shift=1-scene.shift))
    else:
        check(mode == "hide", "unregistered memory change")

    def edit(seat, i, view):
        if seat != s or i <= p:
            return view
        receipt = view_at(other, s, i)[p][3:] if mode == "swap" else (None, None)
        return view[:p] + (view[p][:3] + receipt,) + view[p+1:]

    return edit


def outcome(scene, rule, mode):
    base = kept(scene)
    s, event = scene.side, scene.event
    rows = play(scene, rule, edit=change_memory(scene, mode))
    early = slice(0, event+1)
    check(all(rows[k][early] == base[k][early] for k in (0, 1)), "early physical change")
    check(all(r[1] == 0 for r in rows[1-s]), "peer adopted")
    times = [i for i, row in enumerate(rows[s]) if row[1] != base[s][i][1]]
    stop = times[0] if times else None
    check(not times or times == list(range(stop, scene.n)), "nonpersistent change")
    check(not times or scene.early, "release without advance")
    mask = encoded(rows)
    check(rows == expand(scene, mask), "invalid arm ledger")
    return [*mask, stop, difference(scene, base, rows)]


def pair_test(pair, left, right, mode):
    """At least one actual local difference must precede any policy separation."""
    start = pair["first"][0] if pair["first"] and mode != "hide" else None
    l, r = left[2], right[2]
    fork = None if l == r else min(t for t in (l, r) if t is not None)
    seen = start is not None and r is not None and start <= r
    ready = seen and l is None and safe(left[3]) and safe(right[3]) and right[3][0][0] > 0
    hit = ready and pair["free"]
    c = Counter(pairs=1)
    c["fork"] = int(fork is not None)
    c["fork_without_evidence"] = int(fork is not None and (start is None or fork < start))
    c["kept_both"] = int(l is None and r is None)
    c["stopped_both"] = int(l is not None and r is not None)
    c["wrong_left"] = int(l is not None)
    c["right_released"] = int(r is not None)
    c["opposite_only"] = int(l is not None and r is None)
    c["safe_after_evidence"] = int(ready)
    c["hit"] = int(hit)
    c["hit_strict_both"] = int(hit and right[3][1][0] > 0)
    c["would_pay_naturally"] = int(ready and not pair["free"])
    c["missed_free_split"] = int(start is not None and pair["free"] and not hit)
    check(not c["fork_without_evidence"], "unexplained first fork")
    return [start, fork, l, r, int(ready), int(hit)], c


def treatment(label, rules, population, expected):
    logs = defaultdict(list)
    totals = defaultdict(lambda: defaultdict(Counter))
    pairs = defaultdict(lambda: defaultdict(Counter))
    altered = defaultdict(Counter)
    saved = {}
    for scene in population:
        results = {}
        for name, rule in rules.items():
            for mode in ("actual", "hide", "swap"):
                if mode == "swap" and scene.shift not in (0, 1):
                    continue
                arm = name + "_" + mode
                action = outcome(scene, rule, mode)
                results[arm] = action
                delta = action[3]
                seen = count(delta)
                seen["stopped"] = int(action[2] is not None)
                seen["protected"] = int(scene.shift == 0 and action[2] is None)
                seen["false_stop"] = int(scene.shift == 0 and action[2] is not None)
                seen["unchanged_behavior"] = int(action[2] is None)
                seen["unresolved_no_next"] = int(scene.event == scene.n-1)
                for key in groups(scene):
                    totals[arm][key].update(seen)
                if mode != "actual":
                    original = results[name + "_actual"]
                    c = altered[arm]
                    c["cases"] += 1
                    c["different_actions"] += original[:2] != action[:2]
                    c["different_holder_total"] += original[3][0][0] != action[3][0][0]
                    c["different_peer_total"] += original[3][1][0] != action[3][1][0]
                    c["lost_release"] += original[2] is not None and action[2] is None
                    c["added_release"] += original[2] is None and action[2] is not None
        logs[label + "_" + scene.plant + ".jsonl"].append(line(dict(scene=scene, arms=results)))
        if scene.shift in (0, 1):
            saved[scene] = results
    for scene, left in saved.items():
        if scene.shift != 0:
            continue
        right = saved[scene._replace(shift=1)]
        pair = primary(scene)
        scores = {}
        for arm in left:
            mode = arm.rsplit("_", 1)[1]
            values, counts = pair_test(pair, left[arm], right[arm], mode)
            scores[arm] = values
            for key in groups(scene):
                pairs[arm][key].update(counts)
        logs[label + "_pairs.jsonl"].append(line(dict(key=scene, checks=scores)))
    for arm in totals:
        n = expected // 2 if arm.endswith("_swap") else expected
        check(totals[arm]["all"]["cases"] == n, "arm size")
        check(pairs[arm]["all"]["pairs"] * 4 == expected, "pair size")
    files = {k: "".join(v) for k, v in logs.items()}
    files[label + ".json"] = pretty(dict(totals=totals, pairs=pairs, altered=altered))
    return files


def second():
    return treatment("trial", dict(calendar=calendar, speed=speed), development(), 80)


if __name__ == "__main__":
    record_once(second())
