"""First paired study. Natural early arrivals and notification timing."""

from itertools import product
from typing import NamedTuple

from book import Ledger, csv_text, files, group
from habit import Habit
from world import (compare, first_difference, first_stop, interval, receipt,
                   require, run, visible)


class Pair(NamedTuple):
    period: int
    event: int
    first: int
    old: int
    advance: int
    shared: int
    moved: int
    tail: int


MODES = "immediate keep exact pooled finish older mask swap stop probe".split()


def grid(held):
    periods = (16, 23) if held else (14, 19)
    positions = (16, 20) if held else (15, 18)
    advances = range(-1, 5 if held else 4)
    moved = (-5, 5) if held else (4,)
    for params in product(periods, positions, (0, 1), (0, 2), advances, (0, 1), moved):
        yield Pair(*params, 7 if held else 5)


def schedule(c, arm, plain=False):
    ticks = []
    for j in range(c.event + c.tail + 1):
        t = 8 + j * c.period
        shift = 4 if j < 3 else int(j >= 13) * arm * c.moved
        early = c.old if j == 7 else c.advance if j == c.event and not plain else 0
        pair = (t + shift, t - early)
        ticks.append(pair if c.first == 0 else pair[::-1])
    return ticks


def trial(c, ticks, mode, replacement=None):
    kind = {"mask": "exact", "swap": "exact", "stop": "keep", "probe": "keep"}.get(mode, mode)

    def modify(j, side, value):
        if side != c.first and j == c.event and mode in ("mask", "swap"):
            return replacement
        return value

    def force(j, side, choice, past):
        if side == c.first or j <= c.event or mode not in ("stop", "probe"):
            return choice
        if mode == "probe" and j > c.event + 1:
            sample = past[c.event + 1]
            floor = min(r.done - r.send for r in past[:c.event + 1])
            return int(sample.done - sample.send > floor + 1)
        return 0

    return run(ticks, c.first, c.shared, lambda: Habit(kind), modify, force)


def natural(c, arm, old):
    # Separate attribution for the pulse itself. Neither list is the
    # policy baseline for a different physical workload.
    control = trial(c, schedule(c, arm, True), "keep")
    result = []
    for s in (1 - c.first, c.first):
        a, b = old[s][c.event], control[s][c.event]
        require(all((interval(x), receipt(x)) == (interval(y), receipt(y))
                    for j, (x, y) in enumerate(zip(old[s], control[s], strict=True))
                    if j != c.event), "spillover")
        result.extend([interval(a) - interval(b), receipt(a) - receipt(b)])
    return result


def family(c):
    f = 1 - c.first
    times = [schedule(c, arm) for arm in (0, 1)]
    trials = [{key: trial(c, dates, key) for key in MODES if key != "swap"} for dates in times]
    for arm in (0, 1):
        opposite = trials[1 - arm]["keep"][f][c.event]
        trials[arm]["swap"] = trial(c, times[arm], "swap", opposite.known - opposite.send)
        modes = trials[arm]
        keep = modes["keep"]
        old = tuple(row[4:13] for row in keep)
        base = tuple(row[4:13] for row in modes["immediate"])
        require(compare(old, base)[6] == 1 and all(r.wait == 1 for r in keep[f][4:]),
                "no valuable habit")
        for key, trial_log in modes.items():
            if key != "immediate":
                require(all(a[:c.event + 1] == b[:c.event + 1]
                            for a, b in zip(keep, trial_log, strict=True)), "early policy change")
    return times, trials


SCENES = ("id arm period event first old advance shared moved tail calendar "
          "usefulF usefulP pulseF pulseP lagF lagP costF delayF costP delayP").split()
BASE = "id rule shared old advance moved distinct all_same stop0 stop1".split()
SCORES = ("hit false_stop missed timely_gain harmed0 harmed1 item_loss0 item_loss1 "
          "no_work_loss no_lag_loss extra_test saveF0 saveP0 saveF1 saveP1").split()


def build(held=False):
    book = Ledger()
    scenes, pairs = [], []
    for i, c in enumerate(grid(held)):
        times, trials = family(c)
        f, p, e = 1 - c.first, c.first, c.event
        costs = []
        stats = [{}, {}]
        for arm, modes in enumerate(trials):
            keep, now = modes["keep"], modes["immediate"]
            a, b = keep[f][e], keep[p][e]
            delta = natural(c, arm, keep)
            costs.append(delta)
            earlier = [sum(interval(x) - interval(y)
                           for x, y in zip(now[s][4:13], keep[s][4:13])) for s in (f, p)]
            scenes.append((i, arm, *c, book.index(times[arm]), *earlier,
                           interval(a), interval(b), receipt(a), receipt(b), *delta))
            for key in MODES:
                stats[arm][key] = book.add(i, arm, key, modes, f, e + 1)
        x, y = (t["keep"][f] for t in trials)
        diff = first_difference(x, y)
        same = int(visible(x) == visible(y))
        for kind in MODES:
            s0, s1 = (row[kind] for row in stats)
            logs = [t[kind][f] for t in trials]
            early = any(a.wait != b.wait for arm, log in enumerate(logs)
                        for a, b in zip(log[:e + 1], trials[arm]["keep"][f][:e + 1]))
            false = any(not w.wait for w in logs[0][e + 1:])
            missed = any(w.wait for w in logs[1][e + 1:])
            ok = not (early or false or missed)
            clean = bool(s0["keep_clean"] and s1["keep_clean"])
            effect = ok and clean and s1["keep_gain"]
            work = not any(z[0] > 0 or z[2] > 0 for z in costs)
            quick = not any(z[1] > 0 or z[3] > 0 for z in costs)
            gains = [row["keep_save" + "AB"[s]] for row in (s0, s1) for s in (f, p)]
            values = [i, kind, c.shared, c.old, c.advance, c.moved, diff, same,
                      s0["first_stop"], s1["first_stop"], int(ok), int(false), int(missed),
                      int(effect), s0["keep_harm"], s1["keep_harm"],
                      1 - s0["keep_clean"], 1 - s1["keep_clean"], int(effect and work),
                      int(effect and work and quick), int(early or kind == "probe"), *gains]
            pairs.append(dict(zip(BASE + SCORES, values, strict=True)))
    require(len(scenes) == (768 if held else 320), "site count")

    def groups(r):
        yield (r["rule"], "all", "*", "*", "*")
        yield (r["rule"], "cell", r["shared"], r["old"], r["advance"])

    out = book.tables()
    out.update(cases=csv_text(SCENES, scenes),
               pairs=csv_text(BASE + SCORES, (row.values() for row in pairs)),
               summary=group(pairs, ["rule", "scope", "shared", "old", "advance"], SCORES, groups))
    return files("hold" if held else "dev", out)
