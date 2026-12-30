"""Post-evaluation limits. Only frozen trajectories are used.

Counterfactual rows for a fully stopped schedule are expanded from its stored
actions. No new observers are proposed and the old works are never changed.
"""

from collections import Counter, defaultdict
import json
from pathlib import Path

from first import line, pretty, record_once
from world import Scene, check, expand, view_at


def read(name):
    for text in Path(name + ".jsonl").read_text().splitlines():
        yield json.loads(text)


def load_all():
    physical = {}
    decisions = {}
    for plant in ("heat", "plain", "light"):
        for row, checked in zip(read("field_" + plant), read("checked_" + plant), strict=True):
            scene = Scene(*row["scene"])
            check(row["scene"] == checked["scene"] and scene not in physical, "alignment")
            physical[scene] = row
            decisions[scene] = checked["arms"]
    check(len(physical) == 5184, "all held schedules")
    return physical, decisions


def eligible(scene):
    return scene.early > 0 and scene.event + 1 < scene.n


def suffix(scene, item):
    s = scene.side
    base = item["rows"]
    other = expand(scene, item["stop"])
    j = scene.event + 1
    check(j < scene.n and all(x[:j] == y[:j] for x, y in zip(base, other)), "suffix")
    differences = {tuple(base[k][i][3] - other[k][i][3] for k in (s, 1-s))
                   for i in range(j, scene.n)}
    check(len(differences) == 1, "not stationary")
    gains = differences.pop()
    check(all(row[0] == v * (scene.n-j) for row, v in zip(item["release"], gains)),
          "individual suffix costs")
    if gains[0] < 0:
        tag = "protect"
    elif gains[1] < 0:
        tag = "transfer"
    else:
        check(gains[0] > 0, "undecided")
        tag = "safe"
    return tag, gains


def key_at(scene, item, index):
    return scene.wait, view_at(item["rows"], scene.side, index)


def observed_early(key):
    _, view = key
    gaps = [a[0]-b[0] for a, b in zip(view, view[1:])]
    return any(t < gaps[0] for t in gaps[2:])


def classify_groups(physical, decisions):
    membership = defaultdict(list)
    labels = defaultdict(set)
    no_light = defaultdict(set)
    history = {}
    group_type = {}
    gain = {}
    c = Counter()
    for scene, row in physical.items():
        c["total"] += 1
        last = key_at(scene, row, scene.n-1)
        check(observed_early(last) == eligible(scene), "admissibility at final decision")
        if not scene.early:
            c["no_early"] += 1
            continue
        if not eligible(scene):
            c["no_next"] += 1
            continue
        c["eligible"] += 1
        tag, gains = suffix(scene, row)
        c[tag] += 1
        group_type[scene] = tag
        gain[scene] = gains
        membership[last].append(scene)
        trace = tuple(key_at(scene, row, i) for i in range(scene.n))
        check(history.setdefault(last, trace) == trace, "different previous views")
        for i in range(scene.n):
            key = trace[i]
            check(observed_early(key) == (i > scene.event), "first known advance")
            if i > scene.event:
                labels[key].add(tag)
                if scene.plant != "light":
                    no_light[key].add(tag)

    evidence = []
    for group in sorted(membership, key=lambda k: line(k)):
        members = membership[group]
        mass = Counter(group_type[item] for item in members)
        good, need, harm = (mass[k] for k in ("safe", "protect", "transfer"))
        pure = good == len(members)
        c["terminal_groups"] += 1
        c["all_safe_groups"] += pure
        c["max_safe_releases"] += good if pure else 0
        c["mixed_groups"] += bool(good and (need or harm))
        c["mixed_cases"] += len(members) if good and (need or harm) else 0
        c["unavoidable_binary_errors"] += min(good, need+harm)
        c["personal_max_no_own_harm"] += len(members) if not need else 0
        c["personal_would_transfer"] += harm if not need else 0
        c["additional_safe_but_ambiguous_peer"] += good if not need and harm else 0
        if labels[group] != set(mass):
            raise AssertionError("terminal labels")
        rows = []
        for scene in members:
            trace = history[group]
            when = next((i for i, k in enumerate(trace) if labels.get(k) == {"safe"}), None)
            exact = decisions[scene]["cautious_actual"][2]
            loose = decisions[scene]["relaxed_actual"][2]
            check((when is not None) == pure, "terminal maximality")
            c["cautious_different_time"] += when != exact
            c["cautious_missed_safe"] += when is not None and exact is None
            c["cautious_outside_certificate"] += exact is not None and when is None
            c["relaxed_outside_certificate"] += loose is not None and when is None
            c["relaxed_outside_with_harm"] += loose is not None and when is None and group_type[scene] != "safe"
            if when is not None:
                c["first_certificate_delay_" + str(when-scene.event)] += 1
            rows.append([scene, group_type[scene], gain[scene], when, exact, loose])
        evidence.append(line(dict(signal=group, cases=rows)))
    return c, membership, labels, no_light, "".join(evidence)


def main_pairs(physical, decisions, labels, no_light):
    summary = Counter()
    traces = []
    partners = set()
    for pair in read("field_pairs"):
        summary["pairs"] += 1
        if not pair["free"] or pair["first"] is None:
            continue
        scene = Scene(*pair["key"])._replace(shift=1)
        observed = physical[scene]
        alternate = scene._replace(plant="light", shift=0)
        s = scene.side
        summary["free_splits"] += 1
        check(scene not in partners and alternate not in partners, "matching reuse")
        partners.update((scene, alternate))
        row = physical.get(alternate)
        if row is None:
            summary["unmatched"] += 1
            continue
        trace = [key_at(scene, observed, i) for i in range(scene.n)]
        equal = [key_at(alternate, row, i) for i in range(scene.n)] == trace
        summary["matched"] += 1
        summary["equal_all_views"] += equal
        summary["identical_physical_stream"] += observed["rows"][s] == row["rows"][s]
        certain = any(labels.get(k) == {"safe"} for k in trace)
        restricted = any(no_light.get(k) == {"safe"} for k in trace)
        summary["safe_without_light"] += restricted
        summary["safe_across_plants"] += certain
        first = decisions[scene]["relaxed_actual"][2]
        hidden = decisions[alternate]["relaxed_actual"][2]
        summary["actual_free_hits"] += first is not None
        summary["simultaneous_wrong_release"] += first is not None and first == hidden
        good = suffix(scene, observed)[1]
        bad = suffix(alternate, row)[1]
        check(min(good) > 0 and max(bad) < 0, "opposite obligations")
        if equal:
            for k, who in enumerate(("holder", "peer")):
                summary["last_loss_" + who] -= bad[k]
                if first is not None:
                    summary["actual_loss_" + who] -= bad[k] * (scene.n-first)
                    summary["actual_gain_" + who] += good[k] * (scene.n-first)
        traces.append(line(dict(benefit=scene, counterexample=alternate, equal=equal,
                                per_release=[good, bad], free_pair_first=pair["first"],
                                stops=[first, hidden], restricted=restricted, certain=certain)))
    return summary, "".join(traces)


def transfer_pairs(physical):
    counts = Counter()
    evidence = []
    for scene, row in physical.items():
        if scene.plant != "heat" or scene.shift != -3 or not eligible(scene):
            continue
        twin = scene._replace(shift=scene.wait+1)
        other = physical[twin]
        counts["pairs"] += 1
        s = scene.side
        keep_here, keep_there = row["rows"], other["rows"]
        stop_here = expand(scene, row["stop"])
        stop_there = expand(twin, other["stop"])
        check(keep_here[s] == keep_there[s] and stop_here[s] == stop_there[s], "local stream")
        indices = list(range(scene.event+1, scene.n))
        for i in indices:
            counts["suffix_positions"] += 1
            for k, a, b in ((1, keep_here, keep_there), (0, stop_here, stop_there)):
                check(a[s][i] == b[s][i] and a[s][i][1] == k * scene.wait, "holder")
                check(a[1-s][i][1] == b[1-s][i][1] == 0, "peer still immediate")
                counts["action_checks"] += 1
            check(keep_here[1-s][i] == stop_here[1-s][i], "far-side charge")
            check(keep_there[1-s][i][3] + 1 == stop_there[1-s][i][3], "lost warmth")
        # Select from the two recorded alternatives for each independent batch.
        for actions in range(1 << len(indices)):
            own = (0, 0)
            peer = [0, 0]
            for j, i in enumerate(indices):
                if (actions >> j) & 1:
                    check(stop_here[s][i] == stop_there[s][i], "mixed stop")
                    own = (own[0]+keep_here[s][i][3]-stop_here[s][i][3],
                           own[1]+keep_there[s][i][3]-stop_there[s][i][3])
                    peer[0] += stop_here[1-s][i][3]-keep_here[1-s][i][3]
                    peer[1] += stop_there[1-s][i][3]-keep_there[1-s][i][3]
                else:
                    check(keep_here[s][i] == keep_there[s][i], "mixed hold")
            check(own[0] == own[1] == actions.bit_count() * scene.wait, "own gain")
            check(peer == [0, actions.bit_count()], "peer charge")
            counts["action_strings"] += 1
            counts["strings_harming_one_peer"] += actions != 0
        evidence.append(line(dict(far=scene, near=twin, positions=len(indices),
                                  full_stop=[suffix(scene, row)[1], suffix(twin, other)[1]])))
    return counts, "".join(evidence)


def fifth():
    physical, decisions = load_all()
    bound, membership, labels, light_removed, groups = classify_groups(physical, decisions)
    paired, aliases = main_pairs(physical, decisions, labels, light_removed)
    transfer, neighbors = transfer_pairs(physical)
    check(len(membership) == bound["terminal_groups"], "missing group")
    return {"bounds.json": pretty(dict(classes=bound, primary=paired, transfer=transfer)),
            "classes.jsonl": groups, "aliases.jsonl": aliases, "neighbors.jsonl": neighbors}


if __name__ == "__main__":
    record_once(fifth())
