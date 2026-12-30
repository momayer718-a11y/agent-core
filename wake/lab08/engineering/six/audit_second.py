"""Validate short intervals, historical reading edits and opposite targets."""

from itertools import product

from review import agree, check, deviations, local, read_table, timeline
from review_pairs import audit


NAMES = ("immediate keep exact bridge carry bounce tail older mask swap "
         "toggle stop probe").split()


def list_cases(held):
    inputs = product([19, 25] if held else [18, 21], (0, 1),
                     [0, 1, 3, 4, 6] if held else [0, 1, 2], (0, 1),
                     [-2, 0, 1, 2, 3, 4] if held else [-2, 0, 1, 2, 3],
                     [0, 1, 2] if held else [0, 2])
    for d, first, width, reset, b, u in inputs:
        if width or not reset:
            yield dict(period=d, first=first, width=width, reset=reset, advance=b,
                       other=u, event=(24 if held else 20), tail=(8 if held else 6))


def dates(c, arm):
    e = c["event"]
    anchor = [8 + c["period"] * j for j in range(e + 1 + c["tail"])]
    priority = [v + (4 if i < 3 else arm * 8 * (i >= 13)) for i, v in enumerate(anchor)]
    rear = list(anchor)
    rear[7] -= 2
    for i in range(e - c["width"], e):
        rear[i] += 2
    if c["reset"]:
        for i in range(e - c["width"], len(anchor)):
            priority[i] += 2
        for i in range(e, len(anchor)):
            rear[i] += 2
    priority[e] -= c["other"]
    rear[e] -= c["advance"]
    return tuple(zip(rear, priority)) if c["first"] else tuple(zip(priority, rear))


def nominal(c, arm):
    # Without F's single pulse it waits one tick. The only blocked report
    # can be P finishing right when F submits.
    p = (1, int(not arm and not c["other"]))
    return [(2, 0), p] if c["first"] else [p, (2, 0)]


def verify_actions(c, worlds):
    p, e = c["first"], c["event"]
    for arm, data in enumerate(worlds):
        for name, sides in data.items():
            for s, side in enumerate(sides):
                seq = local(side)
                z = [x or 0 for x in deviations(seq)]
                forced = p != s
                seen = []
                active = stopped = False
                for j, (day, action, dt, message) in enumerate(seq):
                    if j:
                        old = j - 1
                        if not seq[old][1] and old and seq[old][2] > 1 + min(q[2] for q in seq[:old]):
                            active = True
                        if (seq[old][1] and name not in ("immediate", "keep", "stop", "probe")
                                and (z[old] > 0 or name == "tail")):
                            if name == "exact":
                                key = z[old]
                            elif name == "carry":
                                key = sum(z[:j])
                            elif name == "bridge":
                                key = z[old] + (z[old - 1] if old else 0)
                            elif name == "toggle" and old == e and z[j] in (0, -4):
                                key = 4 + z[j]
                            else:
                                key = -z[j]
                            value = seq[old - int(name == "older")][3]
                            if forced and old == e and name == "swap":
                                sample = worlds[1 - arm]["keep"][s][e]
                                value = sample[4] - sample[1]
                            if key > 0 and not (name == "mask" and forced and old == e):
                                values = [x for k, x in seen if k == key]
                                if values and all(v > value for v in values):
                                    stopped = True
                                seen.append((key, value))
                    wanted = int(active and not stopped and name != "immediate")
                    if forced and j > e and name in ("stop", "probe"):
                        wanted = int(name == "probe" and j > e + 1 and seq[e + 1][2] > 2)
                    check(wanted == action, ("clock decision", j, name))


def strata(c):
    yield "all", "*"
    for k in ("advance", "width", "reset", "other"):
        yield k, c[k]
    yield "clock", str(c["reset"]) + "." + str(c["width"])
    yield "pair", str(c["advance"]) + "." + str(c["other"])


def verify(data, held=False):
    tag = "phase" if held else "short"
    cases = list(list_cases(held))
    check(len(cases) == (648 if held else 200), "total cases")
    output, baseline = audit(tag, data, cases, NAMES, NAMES[:8], dates,
                             lambda c, t, w: timeline(t, w, c["first"], True),
                             nominal, verify_actions, strata)
    twins = iter(read_table(data, tag, "twins"))
    matches = iter(read_table(data, tag, "matches"))
    fixed = "period first width reset advance event tail".split()
    for i, arm, c, observation, results in baseline:
        if arm == 1:
            options = [(j, x["other"]) for j, target, x, obs, score in baseline
                       if target == 0 and obs == observation and all(c[m] == x[m] for m in fixed)]
            same = (i, c["other"]) in options
            j, u = (i, c["other"]) if same else min(options, default=("", ""))
            agree(next(matches), dict(shifted=i, advanceP=c["other"], aligned=j, otherP=u,
                                      candidates=len(options), direct=int(same)), "same record")
        elif not c["reset"] and c["width"] and not c["advance"]:
            new = dict(c, reset=1, advance=2)
            j, target, site, obs, values = next(r for r in baseline if r[1] and r[2] == new)
            mark = c["event"] + 1
            expect = dict(late=i, fresh=j, same_until_received=int(observation[:mark] == obs[:mark]),
                          gap_late=observation[mark][0] - observation[mark - 1][0],
                          gap_fresh=obs[mark][0] - obs[mark - 1][0])
            for k in ("exact", "carry", "bounce", "toggle"):
                expect[k + "0"] = int(results[k]["first_stop"] == mark)
                expect[k + "1"] = int(values[k]["first_stop"] == mark)
            agree(next(twins), expect, "old receipt comparison")
    check(next(twins, None) is None and next(matches, None) is None, "extra comparisons")
    return output
