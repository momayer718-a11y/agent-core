"""Paired development or evaluation. An arm never observes these scores."""

from collections import Counter, defaultdict
import json
from pathlib import Path

from assess import aligned, changes, rotation_wins, stats
from field import check, decode, masks, receipts, run
from station import fixed, immediate


WORLDS = ("press", "meter")


def summary():
    return dict(arms={k: Counter() for k in ("now", "fixed", "erase", "lag", "main")},
                rotations=Counter(), replacement=Counter(), chip=Counter(),
                first=defaultdict(Counter), strata=defaultdict(Counter))


def branches(scene, world, rule, base, current, k, count, won):
    """Replace a prefix in one local copy at a time, after paying for it."""
    records = []
    count["scenes"] += 1
    if k is None:
        count["no_wait"] += 1
        return records
    count["triggered"] += 1
    for s in range(2):
        if current[s][k][1] == current[s][k][0]:
            continue
        other = 1 - s
        alt = run(scene, world, rule, (s, k))
        check(all(alt[z][:k] == current[z][:k] for z in range(2)), "changed physical past")
        check(alt[other][k][1] == current[other][k][1], "other action changed early")
        new, _ = changes(scene, world, base, alt)
        trial = new["joint"]
        count["copies"] += 1
        count["different_action"] += alt[s][k][1] != current[s][k][1]
        count["different_self"] += alt[s][k][3] != current[s][k][3]
        count["different_peer"] += alt[other][k][3] != current[other][k][3]
        count["different_later_action"] += any((x ^ y) >> (k + 1) for x, y in zip(masks(alt), masks(current)))
        count["different_later_finish"] += any(x[3] != y[3] for z in range(2)
                                                for x, y in zip(alt[z][k+1:], current[z][k+1:]))
        count["lost_win"] += won and not trial
        count["gained_win"] += not won and trial
        count["unchanged_win_status"] += won == trial
        records.append([s, k, *masks(alt), trial])
    return records


def record(scene, limit, world, rule, report, remove_chip):
    base = run(scene, world, immediate)
    current = run(scene, world, rule)
    erased = run(scene, world, rule, "erase")
    lagged = run(scene, world, rule, "lag")
    check(base == erased, "unexpected first policy")
    for arm, rows in (("now", base), ("fixed", run(scene, world, fixed)),
                      ("erase", erased), ("lag", lagged), ("main", current)):
        counts, events = changes(scene, world, base, rows)
        report["arms"][arm].update(counts)
    # The last arm above is the natural, untampered run.
    check(decode(scene, world, masks(current)) == current, "reconstruction")
    joint = counts["joint"]
    for key, value in events.items():
        report["first"][key][str(value) if value is not None else "absent"] += 1
    meetings = aligned(scene).bit_count()
    categories = ["shock" if scene.side != -1 else "quiet", "cost_" + str(scene.cost),
                  "limit_" + str(limit), "meet_" + str(meetings),
                  "always" if meetings == scene.n else "never" if not meetings else "sometimes",
                  "equal_inputs" if scene.side == -1 and scene.a == scene.b else "other_inputs"]
    common, independent = rotation_wins(scene, world, base, masks(current))
    check((common & 1) == joint, "zero shift")
    n = scene.n - 1
    hits = common.bit_count()
    c = report["rotations"]
    c["scenes"] += 1
    c["common_trials"] += n
    c["common_wins"] += hits
    c["independent_trials"] += n * n
    c["independent_wins"] += independent
    c["natural_only_pairs"] += (n - hits) * joint
    c["shift_only_pairs"] += hits * (1 - joint)
    c["both_win_pairs"] += hits * joint
    c["neither_win_pairs"] += (n - hits) * (1 - joint)
    c["natural_sometimes_better"] += joint and hits < n
    c["natural_sometimes_worse"] += not joint and hits > 0
    for category in categories:
        report["strata"][category].update(counts)
        report["strata"][category]["common_wins"] += hits
        report["strata"][category]["independent_wins"] += independent
    copies = branches(scene, world, rule, base, current, events["act"], report["replacement"], joint)
    chip = None
    if remove_chip and scene.side >= 0:
        alt = run(scene, world, rule, "chip")
        a, b = masks(alt)
        check(all(alt[s][:scene.at+1] == current[s][:scene.at+1] for s in range(2)), "changed shock")
        outcome, _ = changes(scene, world, base, alt)
        chip = [a, b, outcome["joint"]]
        c = report["chip"]
        c["copies"] += 1
        c["changed"] += [a, b] != masks(current)
        c["removed_split"] += counts["different"] and a == b
        c["still_split"] += a != b
        c["lost_win"] += joint and not outcome["joint"]
        c["gained_win"] += not joint and outcome["joint"]
    row = dict(scene=scene, limit=limit, actions=masks(current), lag=masks(lagged),
               baseline=stats(base), outcome=stats(current), first=events, joint=joint,
               hurt=counts["hurt"], shift=[common, independent], copies=copies, chip=chip)
    return row, current


def opposition(scene, press, meter):
    """Invert only the first eligible unilateral decision in both physical laws."""
    for i in range(1, scene.n):
        if press[0][i][0] != press[1][i][0]:
            continue
        for s in range(2):
            z = 1 - s
            if any(rows[s][i][1] == rows[s][i][0] or rows[z][i][1] != rows[z][i][0]
                   for rows in (press, meter)):
                continue
            if receipts(press, s, i) != receipts(meter, s, i):
                continue
            changes_here = []
            for world, rows in zip(WORLDS, (press, meter)):
                acts = masks(rows)
                acts[s] ^= 1 << i
                copy = decode(scene, world, acts)
                changes_here.append([copy[j][i][3] - rows[j][i][3] for j in (s, z)])
            check(changes_here == [[scene.cost - 1, scene.cost], [-1, 0]], "sign reversal")
            return [i, s, *changes_here]
    return None


def compact(obj):
    return json.dumps(obj, separators=(",", ":"), sort_keys=True)


def pretty(obj):
    return json.dumps(obj, indent=2, sort_keys=True) + "\n"


def study(label, cases, build, expected, remove_chip=False):
    reports = {w: summary() for w in WORLDS}
    logs = {w: [] for w in WORLDS}
    reversals = Counter()
    for scene, limit in cases:
        items = [record(scene, limit, w, build(limit), reports[w], remove_chip) for w in WORLDS]
        contrast = opposition(scene, items[0][1], items[1][1])
        reversals["cases"] += 1
        reversals["opposite"] += contrast is not None
        reversals["absent"] += contrast is None
        for world, (row, rows) in zip(WORLDS, items):
            row["opposite"] = contrast
            logs[world].append(compact(row) + "\n")
    check(reversals["cases"] == expected, "incomplete grid")
    reports["paired"] = reversals
    files = {label + "_" + w + ".jsonl": "".join(logs[w]) for w in WORLDS}
    files[label + ".json"] = pretty(reports)
    return files


def save(files):
    """Optional first recording only. Replay uses the in-memory return values."""
    check(not any(Path(k).exists() for k in files), "records already exist")
    for name, text in files.items():
        with Path(name).open("xb") as out:
            out.write(text.encode())
