"""Audit recorded arms, observable conflicts and paired outcomes."""

from collections import Counter, defaultdict

from review import (agree, check, check_run, compare, difference, events, local,
                    read_table, view_counts, write)


def pair_row(c, rule, arms, records, extra):
    f = 1 - c["first"]
    mark = c["event"] + 1
    ref = [a["keep"][f] for a in arms]
    test = [a[rule][f] for a in arms]
    stats = [r[rule] for r in records]
    pre = int(any(trial[:mark] != before[:mark] for trial, before in zip(test, ref)))
    bad = int(stats[0]["first_stop"] != "")
    miss = int(sum(r[1] - r[0] for r in test[1][mark:]) > 0)
    late = int(stats[1]["first_stop"] not in ("", mark))
    success = int(pre + bad + miss == 0)
    right = int(success and stats[0]["keep_clean"] and stats[1]["keep_clean"]
                and stats[1]["keep_gain"])
    work = right * int(all(v["workF"] <= 0 and v["workP"] <= 0 for v in extra))
    mail = work * int(all(v["lagF"] <= 0 and v["lagP"] <= 0 for v in extra))
    facts = dict(prior_change=pre, false_stop=bad, missed=miss, late_release=late, hit=success,
                 paid_clean=right, cost_clean=work, lag_clean=mail)
    prefix = dict(distinct=difference(*ref), same=int(local(ref[0]) == local(ref[1])))
    for k, rec in enumerate(stats):
        suffix = str(k)
        prefix["stop" + suffix] = rec["first_stop"]
        for field in ("harm", "clean", "joint"):
            facts[("keep_joint" if field == "joint" else field) + suffix] = rec["keep_" + field]
        facts["now_joint" + suffix] = rec["now_joint"]
        facts["saveF" + suffix] = rec["keep_save" + "AB"[f]]
        facts["saveP" + suffix] = rec["keep_save" + "AB"[1 - f]]
    return prefix, facts


def audit(tag, data, cases, methods, online, calendar, simulate, plain, decisions, groups):
    def read(name):
        return read_table(data, tag, name)

    schedules, strips = events(data, tag)
    site_rows, trial_rows, pair_rows = (iter(read(k)) for k in ("cases", "runs", "pairs"))
    counts = defaultdict(Counter)
    boundaries = {v: defaultdict(list) for v in ("received", "decision", "all")}
    histories, baseline = [], []
    jobs = 0
    for i, c in enumerate(cases):
        first = c["first"]
        focal = 1 - first
        e = c["event"]
        worlds, results, deltas = [], [], []
        for arm in range(2):
            scene = next(site_rows)
            agree(scene, dict(id=i, arm=arm, **c), "site")
            dates = schedules[int(scene["calendar"])]
            check(dates == calendar(c, arm), "calendar")
            rows = [next(trial_rows) for _ in methods]
            logs, costs = {}, {}
            for row, key in zip(rows, methods, strict=True):
                agree(row, dict(id=i, arm=arm, rule=key), "run")
                record = simulate(c, dates, strips[int(row["trace"])])
                logs[key] = record
                jobs += 2 * len(dates)
                check(all(sub == a for a, sub, *_ in record[first]), "changed first worker")
                if key in online:
                    histories.extend((key, s, r) for s, r in enumerate(record))
            for row in rows:
                key = row["rule"]
                costs[key] = check_run(row, logs, focal, e + 1)
            base = logs["keep"]
            check(compare([x[4:13] for x in base],
                          [x[4:13] for x in logs["immediate"]])["joint"], "no old gain")
            check(all(r[1] == r[0] + 1 for r in base[focal][4:]), "no stable wait")
            delta = {}
            control = plain(c, arm)
            for s, label in ((first, "P"), (focal, "F")):
                a, _, _, d, u = base[s][e]
                delta["event_work" + label] = d - a
                delta["event_lag" + label] = u - d
                delta["work" + label] = d - a - control[s][0]
                delta["lag" + label] = u - d - control[s][1]
            agree(scene, delta, "cost of the arrival")
            worlds.append(logs)
            results.append(costs)
            deltas.append(delta)

            # Direct observation classes by time relative to one's own first
            # arrival. Submission is arrival plus the chosen wait.
            obs = tuple((a - base[focal][0][0], b - a, d - base[focal][0][0],
                         u - base[focal][0][0]) for a, b, _, d, u in base[focal])
            boundaries["received"][obs[:e + 1]].append(arm)
            boundaries["decision"][(*obs[:e + 1], obs[e + 1][0])].append(arm)
            boundaries["all"][obs].append(arm)
            baseline.append((i, arm, c, obs, costs))
        decisions(c, worlds)
        for key in methods:
            pre, values = pair_row(c, key, worlds, results, deltas)
            agree(next(pair_rows), dict(id=i, rule=key, **c, **pre, **values), "pair")
            for factor, level in groups(c):
                tally = counts[key, factor, str(level)]
                tally.update(values)
                tally["n"] += 1
    check(all(next(r, None) is None for r in (site_rows, trial_rows, pair_rows)), "extra rows")
    for row in read("summary"):
        tally = counts.pop((row["rule"], row["factor"], row["level"]))
        agree(row, tally, "group scores")
    check(not counts, "missing summary")
    for row in read("bounds"):
        buckets = boundaries.pop(row["view"])
        shared = [v for v in buckets.values() if 0 in v and 1 in v]
        loss = sum(len(v) - max(v.count(0), v.count(1)) for v in shared)
        agree(row, dict(scenes=2 * len(cases), groups=len(buckets), conflicting=len(shared),
                        affected=sum(map(len, shared)), unavoidable=loss), "error bound")
    check(not boundaries, "missing view")
    decisions_n, kinds, both, waits = view_counts(histories)
    check(kinds == both, "unmirrored observations")
    report = write("sample pairs runs jobs local_decisions distinct both_names waits",
                   [[tag, len(cases), len(methods) * 2 * len(cases), jobs,
                     decisions_n, kinds, both, waits]])
    return report, baseline
