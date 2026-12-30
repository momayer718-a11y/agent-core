"""Independent service and maintenance replay for the third paired study."""

from itertools import product

from review import (agree, check, deviations, local, read_table, timeline)
from review_pairs import audit


RULES = "immediate keep bounce floor fixed loose older finish mask swap stop probe".split()


def scenarios(held):
    machines = [0, 2, 3, 5, 7] if held else [0, 2, 3, 4]
    for period, first, old, advance, other, k in product(
            [20, 23] if held else [18, 19], (0, 1), (0, 2), (0, 2),
            range(3) if held else (0, 2), machines):
        for pause in range(max(1, k)):
            yield dict(period=period, first=first, old=old, advance=advance,
                       other=other, cycle=k, phase=pause,
                       event=20 if held else 18, tail=8 if held else 6)


def dates(c, arm):
    e = c["event"]
    base = range(8, 8 + c["period"] * (e + c["tail"] + 1), c["period"])
    p, f = list(base), list(base)
    for i in (0, 1, 2):
        p[i] += 4
    if arm:
        p[13:] = [v + 8 for v in p[13:]]
    p[e] -= c["other"]
    f[7] -= c["old"]
    f[e] -= c["advance"]
    return tuple(zip(f, p)) if c["first"] else tuple(zip(p, f))


def next_open(c, start, sending):
    # One later submission and at most one isolated closure on each side
    # of it. Four successive ticks must include an open one.
    k = c["cycle"]
    return min(t for t in range(start, start + 4)
               if t not in sending and (not k or t % k != c["phase"]))


def simulate(c, times, path):
    stripped = [(a, b, 0, d, e, 0) for a, b, _, d, e, _ in path]
    jobs = timeline(times, stripped, c["first"], False)
    sending = {r[1] for side in jobs for r in side}
    for s, side in enumerate(jobs):
        for j, r in enumerate(side):
            known = next_open(c, r[3], sending)
            check(known - r[3] == path[j][s * 3 + 2], "board accounting")
            check(not j or side[j - 1][4] <= r[0], "late before use")
            side[j] = (*r[:4], known)
    return jobs


def quiet(c, arm, j):
    # Calendar without the focal advance, previous habit retained.
    f = 8 + j * c["period"] + 1
    p = f - 1 if j == 7 else f - 1 + 8 * arm - c["other"]
    check(f != p, "unexpected ordinary tie")
    costs = [(w, next_open(c, t + 1, {p, f}) - t - 1) for w, t in ((1, p), (2, f))]
    return costs[::-1] if c["first"] else costs


def verify_actions(worlds, c):
    p, e = c["first"], c["event"]
    for arm, modes in enumerate(worlds):
        for rule, logs in modes.items():
            for s in (0, 1):
                hist = local(logs[s])
                z = [x or 0 for x in deviations(hist)]
                evidence = [r[2 if rule == "finish" else 3] for r in hist]
                if rule in ("mask", "swap") and s != p:
                    alt = worlds[1 - arm]["keep"][s][e]
                    evidence[e] = None if rule == "mask" else alt[4] - alt[1]
                triggered = revoked = False
                past = []
                for j, (_, wait, duration, _) in enumerate(hist):
                    if j:
                        h = j - 1
                        if h and not hist[h][1] and hist[h][2] >= 2 + min(x[2] for x in hist[:h]):
                            triggered = True
                        if hist[h][1] and z[h] > 0 > z[j] and rule not in ("keep", "stop", "probe"):
                            v = evidence[h - int(rule == "older")]
                            if v is not None:
                                prior = [q for t, q in past if t == z[j]]
                                record = bool(prior) and min(prior) > v
                                fastest = all(q is None or q >= v for q in evidence[:h])
                                if rule == "bounce":
                                    stop = record
                                elif rule == "loose":
                                    stop = fastest
                                elif rule == "fixed":
                                    stop = v == 1 and record
                                else:
                                    stop = fastest and record
                                revoked = revoked or stop
                                past.append((z[j], v))
                    choice = int(triggered and not revoked and rule != "immediate")
                    if rule in ("stop", "probe") and s != p and j > e:
                        choice = int(rule == "probe" and j > e + 1 and hist[e + 1][2] > 2)
                    check(wait == choice, ("board decision", rule, j))


def examine(c, worlds, i, charges, safety, pairs):
    f, p, e = 1 - c["first"], c["first"], c["event"]
    verify_actions(worlds, c)
    extra = 0
    common = {k: c[k] for k in ("old", "advance", "other", "cycle", "phase", "period", "first")}
    past = []
    differences = {name: [] for name in RULES}
    for arm, rows in enumerate(worlds):
        keep = rows["keep"]
        reports = [[q[4] - q[3] for q in stream] for stream in keep]
        normal = quiet(c, arm, 7)
        prior = max(reports[s][7] - normal[s][1] for s in (0, 1))
        past.append(prior)
        goal = quiet(c, arm, e)
        pulse = max(reports[s][e] - goal[s][1] for s in (0, 1))
        delays = [sum(r[4] - r[3] - int(r[3] == b[1])
                      for r, b in zip(keep[s], keep[1 - s], strict=True)) for s in (0, 1)]
        extra += sum(delays)
        order = [k for k in RULES if k != "swap"] + ["swap"]
        for key in order:
            test = rows[key]
            lag = [[], []]
            times = []
            for s in (0, 1):
                for j in range(e + 1, len(test[s])):
                    a = test[s][j]
                    times.append(a[4] - keep[s][j][4])
                    lag[s].append(a[4] - a[3] - reports[s][j])
            delta = max(r[-1][4] for r in test) - max(r[-1][4] for r in keep)
            latest = max(lag[0] + lag[1])
            differences[key].append((latest, max(times)))
            agree(next(charges), dict(id=i, arm=arm, rule=key, **common, past_max=prior,
                                      event_max=pulse, maintenanceF=delays[f], maintenanceP=delays[p],
                                      later_max=latest, later_known_max=max(times), end_delta=delta,
                                      later_lagF=sum(lag[f]), later_lagP=sum(lag[p]),
                                      later_count=sum(v > 0 for v in lag[0] + lag[1])), "price")
    for name in RULES:
        line = next(pairs)
        good = int(line["lag_clean"])
        through = int(good and max(a for a, b in differences[name]) <= 0)
        life = int(through and max(past) <= 0)
        known = int(good and max(b for a, b in differences[name]) <= 0)
        same = int(all(rows[name] == rows["floor"] for rows in worlds))
        agree(next(safety), dict(id=i, rule=name, **common, through=through, lifetime=life,
                                 known_clean=known, surcharge=extra, same_action=same,
                                 hit=line["hit"], cost_clean=line["cost_clean"],
                                 lag_clean=good), "full burden")


def groups(c):
    yield "all", "*"
    for k in ("old", "advance", "other", "period", "cycle"):
        yield k, c[k]
    yield "site", ".".join(map(str, (c["old"], c["advance"], c["other"])))


def verify(data, held=False):
    tag = "test" if held else "board"
    cases = list(scenarios(held))
    check(len(cases) == (864 if held else 320), "wrong sample")
    charges, safety, pairs, witnesses = (iter(read_table(data, tag, v))
                                        for v in ("charges", "safety", "pairs", "witnesses"))
    sequence = iter(range(len(cases)))

    def check_site(c, worlds):
        examine(c, worlds, next(sequence), charges, safety, pairs)

    output, baseline = audit(tag, data, cases, RULES, RULES[:8], dates, simulate,
                             lambda c, arm: quiet(c, arm, c["event"]), check_site, groups)
    ref = {tuple(c.values()): (i, obs) for i, arm, c, obs, result in baseline if not arm}
    for i, arm, c, obs, result in baseline:
        if arm:
            j, peer = ref[tuple(dict(c, other=c["advance"]).values())]
            same = int(obs == ref[tuple(c.values())][1])
            agree(next(witnesses), dict(shifted=i, other=c["other"], aligned=j,
                                        matched_other=c["advance"], direct=same,
                                        equal=int(peer == obs)), "same world")
    check(all(next(it, None) is None for it in (charges, safety, pairs, witnesses, sequence)),
          "extra board data")
    return output
