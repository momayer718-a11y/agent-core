"""First experiment, independent assessment of rules, work and matched cases."""

from collections import Counter, defaultdict
from itertools import product

from review import (agree, check, check_run, compare, deviations, difference, events,
                    local, read_table, timeline, view_counts, write)


RULES = "immediate keep exact pooled finish older mask swap stop probe".split()


def check_decisions(log, label, index, replacement, forced):
    # Search the chronological prefix for a severe immediate obstruction
    # followed by any record low for the relevant early class.
    actions = local(log)
    offsets = deviations(actions)
    first_strike = len(log)
    improvements = []
    for j, (t, w, service, knowledge) in enumerate(actions):
        constrained = forced and j > index and label in ("stop", "probe")
        if constrained:
            value = 0
            if label == "probe" and j > index + 1:
                value = int(actions[index + 1][2] >= 2 + min(x[2] for x in actions[:index + 1]))
        else:
            value = int(label != "immediate" and first_strike < j and not improvements)
        check(w == value, ("wrong decision", label, j))
        if not w and j and service >= 2 + min(x[2] for x in actions[:j]):
            first_strike = min(first_strike, j)
        if not w or label in ("keep", "stop", "probe"):
            continue
        if forced and j == index and label == "mask":
            continue
        k = j - int(label == "older")
        if k < 0 or not offsets[k] or offsets[k] < 0:
            continue

        def observed(p):
            if label == "finish":
                return actions[p][2]
            if label == "swap" and forced and p == index:
                return replacement
            return actions[p][3]

        previous = []
        for p in range(j):
            if not actions[p][1] or (forced and p == index and label == "mask"):
                continue
            q = p - int(label == "older")
            if q < 0 or not offsets[q] or offsets[q] < 0:
                continue
            if offsets[k] == offsets[q] or label == "pooled":
                previous.append(observed(p))
        if previous and observed(j) < min(previous):
            improvements.append(j)


def independent(data, held=False):
    name = "hold" if held else "dev"
    def read(s):
        return read_table(data, name, s)

    clocks, paths = events(data, name)
    cases, runs, comparison = (iter(read(n)) for n in ("cases", "runs", "pairs"))
    params = product([16, 23] if held else [14, 19], [16, 20] if held else [15, 18],
                     range(2), [0, 2], range(-1, 5 if held else 4), range(2),
                     [-5, 5] if held else [4])
    counts = defaultdict(Counter)
    work = 0
    views = []
    n = 0
    for i, (d, e, p, old, a, shared, drift) in enumerate(params):
        f = 1 - p
        tail = 7 if held else 5
        end = e + tail + 1
        n += 1
        logs = [{}, {}]
        outcomes = [{}, {}]
        costs, lags = [], []
        for arm in (0, 1):
            c = next(cases)
            agree(c, dict(id=i, arm=arm, period=d, event=e, first=p, old=old,
                          advance=a, shared=shared, moved=drift, tail=tail), "scenario")
            ticks = clocks[int(c["calendar"])]
            check(len(ticks) == end, "schedule length")
            for j, pair in enumerate(ticks):
                target = 8 + d * j
                check(pair[p] - target == (4 if j < 3 else drift * arm * (j >= 13)), "earlier")
                check(target - pair[f] == old * (j == 7) + a * (j == e), "focal")
            records = [next(runs) for _ in RULES]
            for key, row in zip(RULES, records):
                agree(row, dict(id=i, arm=arm, rule=key), "trial order")
                logs[arm][key] = timeline(ticks, paths[int(row["trace"])], p, shared)
            for key, row in zip(RULES, records):
                outcomes[arm][key] = check_run(row, logs[arm], f, e + 1)
                work += 2 * end
                if key in RULES[:6]:
                    views.extend((key, s, seq) for s, seq in enumerate(logs[arm][key]))
            current = logs[arm]["keep"]
            original = logs[arm]["immediate"]
            good = compare([s[4:13] for s in current], [s[4:13] for s in original])
            check(good["joint"], "habit not beneficial")
            check(all(t == 1 for _, t, _, _ in local(current[f])[4:]), "future habit")
            for k in RULES[1:]:
                check(all(logs[arm][k][s][:e + 1] == current[s][:e + 1] for s in range(2)),
                      "different earlier jobs")
            # Without the pulse both have one service beat and F waits.
            # Only P's notice can be blocked, by F when still synchronized.
            for s, label in [(p, "P"), (f, "F")]:
                arrival, _, _, done, known = current[s][e]
                extra = done - arrival - 1 - (s == f)
                mail = known - done - int(s == p and shared and not arm)
                costs.append(extra)
                lags.append(mail)
                agree(c, {"useful" + label: good["save" + "AB"[s]],
                          "pulse" + label: done - arrival, "lag" + label: known - done,
                          "cost" + label: extra, "delay" + label: mail}, "pulse cost")
        left, right = [log["keep"][f] for log in logs]
        same = int(local(left) == local(right))
        distinct = difference(left, right)
        for k in RULES:
            r = next(comparison)
            for arm in (0, 1):
                other = logs[1 - arm]["keep"][f][e]
                for s in (p, f):
                    check_decisions(logs[arm][k][s], k, e, other[4] - other[1], s == f)
            x, y = (z[k] for z in outcomes)
            mistaken = int(x["first_stop"] != "")
            missed = int(any(q[1] > q[0] for q in logs[1][k][f][e + 1:]))
            hit = int(k != "immediate" and not mistaken and not missed)
            good = int(hit and x["keep_clean"] and y["keep_clean"] and y["keep_gain"])
            fields = dict(hit=hit, false_stop=mistaken, missed=missed, timely_gain=good,
                          harmed0=x["keep_harm"], harmed1=y["keep_harm"],
                          item_loss0=1 - x["keep_clean"], item_loss1=1 - y["keep_clean"],
                          no_work_loss=good * int(max(costs) <= 0),
                          no_lag_loss=good * int(max(costs + lags) <= 0),
                          extra_test=int(k in ("immediate", "probe")))
            for j, rec in enumerate((x, y)):
                fields["saveF" + str(j)] = rec["keep_save" + "AB"[f]]
                fields["saveP" + str(j)] = rec["keep_save" + "AB"[p]]
            agree(r, dict(id=i, rule=k, shared=shared, old=old, advance=a, moved=drift,
                          distinct=distinct, all_same=same, stop0=x["first_stop"],
                          stop1=y["first_stop"], **fields), "paired outcomes")
            for key in [(k, "all", "*", "*", "*"), (k, "cell", str(shared), str(old), str(a))]:
                counts[key].update(fields)
                counts[key]["n"] += 1
    check(n == (384 if held else 160), "denominator")
    check(all(next(r, None) is None for r in (cases, runs, comparison)), "extra rows")
    for row in read("summary"):
        agree(row, counts.pop(tuple(row[k] for k in ("rule", "scope", "shared", "old", "advance"))),
              "group totals")
    check(not counts, "missing cell")
    scope = view_counts(views)
    check(scope[1] == scope[2], "unmirrored view")
    return write("sample pairs runs jobs local_decisions distinct both_names waits",
                 [[name, n, 2 * n * len(RULES), work, *scope]])
