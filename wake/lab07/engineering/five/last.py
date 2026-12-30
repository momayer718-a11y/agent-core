"""Last, post-holdout attribution check. No changes to the decision rule."""

from collections import Counter, defaultdict
import json
from pathlib import Path

from assess import changes
from contrast import interval
from field import Scene, check, decode, masks, receipts, run
from series import WORLDS, compact, pretty, save
from station import immediate


def replacement(past, fast):
    """Replace only the perceived return of each delayed job."""
    mins = {}
    altered = []
    previous = None
    for a, h, f in past:
        group = a - previous if previous is not None else None
        if h:
            f = a + (3 if fast else mins[group] + 1)
        else:
            mins[group] = min(mins.get(group, f - a), f - a)
        altered.append((a, h, f))
        previous = a
    return tuple(altered)


def reporter(fast):
    observe = interval(None)

    def decide(now, past):
        changed = replacement(past, fast)
        check(not changed or changed[-1][2] <= now, "substituted future")
        return observe(now, changed)

    return decide


def advantage(rows, scene, world, s, i):
    """Extra time used if immediate rather than waiting, own and peer."""
    actions = masks(rows)
    actions[s] ^= 1 << i
    alt = decode(scene, world, actions)
    sign = 1 if rows[s][i][1] > rows[s][i][0] else -1
    return [(alt[k][i][3] - rows[k][i][3]) * sign for k in (s, 1 - s)]


def single(rows, s, p, q, elapsed):
    observe = interval(None)
    for j in range(p + 1, q + 1):
        seen = list(receipts(rows, s, j))
        a, h, f = seen[p]
        seen[p] = (a, h, a + elapsed)
        arrival, submitted, _, _ = rows[s][j]
        check(a + elapsed <= arrival, "single substitution timing")
        action = observe(arrival, tuple(seen))
        if j < q:
            check(submitted - arrival == action, "effect before next matching gap")
    return action


def probes(record, world, rows, report, matches):
    scene = Scene(*record["scene"])
    c = report["probes"]
    details = []
    for s in (0, 1):
        group = defaultdict(list)
        for i in range(1, scene.n):
            group[rows[s][i][0] - rows[s][i-1][0]].append(i)
        for gap, indices in group.items():
            wait = [i for i in indices if rows[s][i][0] != rows[s][i][1]]
            if not wait:
                c["untried_groups"] += 1
                continue
            p = wait[0]
            q = next((i for i in indices if i > p), None)
            m = min(rows[s][i][3] - rows[s][i][0] for i in indices if i < p)
            elapsed = rows[s][p][3] - rows[s][p][0]
            benefit = advantage(rows, scene, world, s, p)
            appeared = elapsed < m
            real = benefit[0] > 0
            kind = ("real" if real else "false") if appeared else ("hidden" if real else "slow")
            c["probes"] += 1
            c["apparent"] += appeared
            c["effective"] += real
            c["apparent_off_calendar"] += appeared and rows[0][p][0] != rows[1][p][0]
            c["apparent_on_calendar"] += appeared and rows[0][p][0] == rows[1][p][0]
            section = report["origin"][kind]
            section["probes"] += 1
            item = [s, gap, p, m, elapsed, benefit, q]
            if q is None:
                c["censored"] += 1
                section["censored"] += 1
                details.append(item + [None, None, None, None])
                continue
            c["followed"] += 1
            section["followed"] += 1
            h = rows[s][q][1] - rows[s][q][0]
            fast = single(rows, s, p, q, 3)
            slow = single(rows, s, p, q, m + 1)
            effect = advantage(rows, scene, world, s, q)
            c["prediction_errors"] += (h != appeared or fast != 1 or slow != 0)
            c["fast_only_wait"] += fast == 1 and slow == 0
            c["different_peer_finish"] += fast != slow and effect[1] != 0
            c["different_own_finish"] += fast != slow and effect[0] != 0
            section["natural_repeat"] += h
            section["beneficial_repeat"] += h and effect[0] > 0
            section["harmful_repeat"] += h and effect[0] < 0
            section["missed_repeat"] += not h and effect[0] > 0
            section["correct_stop"] += not h and effect[0] < 0
            section["fast_over_slow_self_saved"] += (fast - slow) * effect[0]
            section["fast_over_slow_peer_saved"] += (fast - slow) * effect[1]
            item += [h, fast, slow, effect]
            details.append(item)
            if scene.side == -1 and appeared:
                key = (q, p, scene.cost, (scene.a, scene.b)[s], rows[s][q][0], receipts(rows, s, q))
                group_name = world + ("_wait" if effect[0] > 0 else "_now")
                matches[key].setdefault(group_name, (record["scene"], s, record["actions"], item))
    return details


def replay_arms(scene, world, baseline, rows, report):
    results = {}
    original, _ = changes(scene, world, baseline, rows)
    for label, fast in (("slow", False), ("fast", True)):
        copy = run(scene, world, reporter(fast))
        alt, _ = changes(scene, world, baseline, copy)
        report["full"][label].update(alt)
        c = report["paired"][label]
        c["scenes"] += 1
        c["actual_only"] += original["joint"] and not alt["joint"]
        c["copy_only"] += not original["joint"] and alt["joint"]
        c["both"] += original["joint"] and alt["joint"]
        c["neither"] += not original["joint"] and not alt["joint"]
        c["different_actions"] += masks(copy) != masks(rows)
        c["actual_hurt_only"] += original["hurt"] and not alt["hurt"]
        c["copy_hurt_only"] += alt["hurt"] and not original["hurt"]
        results[label] = [*masks(copy), alt["joint"], alt["hurt"]]
    return results


def last():
    files = {}
    reports = {}
    matches = defaultdict(dict)
    for world in WORLDS:
        data = Path("held_gap_" + world + ".jsonl").read_text().splitlines()
        check(len(data) == 2560, "held denominator")
        report = dict(probes=Counter(), origin=defaultdict(Counter),
                      full=defaultdict(Counter), paired=defaultdict(Counter))
        ledger = []
        for line in data:
            record = json.loads(line)
            scene = Scene(*record["scene"])
            rows = decode(scene, world, record["actions"])
            baseline = run(scene, world, immediate)
            detail = probes(record, world, rows, report, matches)
            arms = replay_arms(scene, world, baseline, rows, report)
            ledger.append(compact(dict(scene=scene, probes=detail, **arms)) + "\n")
        check(report["probes"]["probes"] == (5544 if world == "press" else 5896), "first tries")
        files["last_" + world + ".jsonl"] = "".join(ledger)
        reports[world] = report
    grouped = {"eligible_keys": len(matches)}
    for name, other in (("within", "press_now"), ("cross", "meter_now")):
        pairs = sorted(k for k, record in matches.items() if "press_wait" in record and other in record)
        grouped[name] = dict(groups=len(pairs), example=None)
        if pairs:
            key = pairs[0]
            grouped[name]["example"] = dict(key=key, wait=matches[key]["press_wait"],
                                             now=matches[key][other])
    reports["matches"] = grouped
    files["last.json"] = pretty(reports)
    return files


if __name__ == "__main__":
    save(last())
