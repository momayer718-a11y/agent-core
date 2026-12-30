"""Independent reconstruction of the change-of-lifetime challenge.

This module imports neither the simulation nor its policy or scoring code.
"""

from collections import Counter, defaultdict, namedtuple
from calendar_check import (Audit, Trace, compare, read, require, unpack,
                            verify_row, write)
from outcome_check import Ceiling, add_costs, assessed, fork


Case = namedtuple("Case", "key lag lead load extra site q old new period radius drift event")
PANELS = (("paths", "guard base now keep"), ("pin", "plain quit cool1"),
          ("hide", "hide2 hide10 both hide7"))
SCORED = "guard base cool1 hide2 hide10 both hide7".split()
BLANK = {"hide2": {2}, "hide10": {10}, "both": {2, 10}, "hide7": {7}}


def grid(lag):
    require(lag in (0, 15), "unknown lag")
    for n in range(960):
        first, rem = divmod(n, 240)
        setup, rem = divmod(rem, 80)
        where, rem = divmod(rem, 16)
        v, w = divmod(rem, 4)
        ld = first % 2
        site = [0, 2, 2, 7, 7][where]
        q = [0, 1, 2, 1, 2][where]
        key = ("U" if lag else "T") + str(n).zfill(4)
        yield Case(key, lag, ld+first//2, ld, setup, site, q, v, w, 18, 5, 2, 9)


def physical(c, branch, arm, raw):
    """Replay one tick at a time. Short and long countdowns expire below zero."""
    schedule = {}
    for j, side in enumerate("ab"):
        for i, w in enumerate(unpack(raw["wait_"+side], 17)):
            if side == "a":
                a = i*18+5
                if i == 9 and arm != "plain":
                    a -= c.lead
                prep = (c.load if i == 9 else c.extra if i == 10 else c.q if i == c.site else 0)
            else:
                a, prep = i*18-2*int(branch and i >= 6), 0
            t = a+w+prep
            require(t not in schedule, "simultaneous strikes")
            schedule[t] = j, i, a, w
    todo = ([], [])
    short, long = [-1, -1], [-1, -1]
    hits = [0]*17
    for tick in range(max(schedule)+1):
        if tick in schedule:
            j, i, arrive, choice = schedule[tick]
            require(i == len(todo[j]), "work out of order")
            done = tick + (1 if long[j] < 0 else (3 if j == 0 else 2))
            todo[j].append((arrive, choice, tick, done, done+c.lag))
            long[j] = -1
            if short[1-j] >= 0:
                require(j == 0 and len(todo[1]) == i+1, "interaction across cycles")
                hits[i] = 1
                long[1] = (18+c.old if i <= 5 else 18+c.new)
                long[0] = -1 if i == 1 and arm == "cool1" else long[1]
            short[j] = 5
        short[0] -= 1
        short[1] -= 1
        long[0] -= 1
        long[1] -= 1
    for i in range(16):
        require(max(seq[i][3] for seq in todo) <= min(seq[i+1][0] for seq in todo),
                "lagging physical work")
    return Trace(tuple(todo[0]), tuple(todo[1]), tuple(hits))


def observed(arm, trace):
    if arm not in BLANK:
        return trace
    masked = tuple(row[:4]+(None,) if i in BLANK[arm] else row for i, row in enumerate(trace.a))
    return Trace(masked, trace.b, trace.hits)


def rebuild(c, channels, decisions):
    both = [{}, {}]
    for arm, stream in channels:
        for branch in (0, 1):
            raw = next(stream)
            compare(raw, dict(arm=arm, pair=c.key, away=branch), "records")
            r = physical(c, branch, arm, raw)
            both[branch][arm] = r
            variant = "base" if arm == "base" else "guard"
            decisions.choices(c, observed(arm, r), variant, arm)
            if arm != "keep" and "keep" not in both[branch]:
                both[branch]["raw:"+arm] = raw
            else:
                verify_row(raw, r, both[branch]["keep"])
    for runs in both:
        for arm in ("guard", "base", "now"):
            verify_row(runs.pop("raw:"+arm), runs[arm], runs["keep"])
        focal = runs["guard"]
        for arm in SCORED + ["keep", "quit"]:
            other = runs[arm]
            for drive in "ab":
                x, y = getattr(focal, drive), getattr(other, drive)
                n = 2 if arm == "cool1" and drive == "a" else 11
                require(x[:n] == y[:n], ("changed prefix", c.key, drive, arm))
        require(focal.a[1][1] == 0 and focal.a[2][1] == 1, "expected training transition")
    return both


def scored(c, worlds, arm):
    groups = [runs | {"usual": observed(arm, runs[arm])} for runs in worlds]
    result = assessed(c, groups, complete=False)
    result.update(arm=arm)
    for branch, label in enumerate(("stay", "away")):
        a = groups[branch]["usual"].a
        start = result[label+"_stop"]
        read_at = a[10][4]
        first = next((i for i, row in enumerate(a) if read_at is not None and row[0] >= read_at), "")
        if label == "away":
            result["away_back"] = next((i for i in range(11, 17)
                                        if start != "" and i > start and a[i][1]), "")
        result[label+"_changed"] = fork(worlds[branch]["guard"].a, a)
        result[label+"_read"] = first
        result[label+"_old"] = a[2][3]-a[2][2]
        result[label+"_new"] = a[10][3]-a[10][2]
    return result


def change(c):
    return ("same", "longer", "shorter")[(c.new > c.old)-(c.new < c.old)]


def forecast(c, arm):
    # These predictions are tested, never used to reconstruct a decision.
    required = c.extra+1
    measured = 1+(c.q if c.site == 2 else 0)
    stop = c.lead == c.load+1 and (arm == "base" or
                                  arm in ("guard", "hide7") and c.old >= measured >= required)
    return int(stop), int(stop and c.new < required), int(stop and c.new >= required)


def collect(counts, c, arm, row, worlds):
    record = counts[(change(c), arm)]
    actual = tuple(row[k] for k in ("retired", "wrong", "success"))
    record.update(n=1, no_lead=int(c.lead == 0), habit=row["habit"], passive=row["passive"],
                  need=row["need"], free=row["free"], success=row["success"],
                  retired=row["retired"], wrong=row["wrong"], back=int(row["stay_back"] != ""),
                  diff=int(row["visible"] != ""), split=int(row["choice"] != ""),
                  early_diff=int(worlds[0]["keep"].a[10] != worlds[1]["keep"].a[10]),
                  hidden_wrong=int(row["wrong"] and
                                   (row["visible"] == "" or row["visible"] > row["stay_stop"])),
                  changed_stay=int(row["stay_changed"] != ""), changed_away=int(row["away_changed"] != ""),
                  prediction_miss=int(actual != forecast(c, arm)))


def bills(book, c, worlds):
    for j, runs in enumerate(worlds):
        for drive in "ab":
            for tag, sl in (("post", slice(11, 17)), ("all", slice(None))):
                for item in ("guard:keep guard:plain base:keep keep:plain quit:keep "
                             "hide10:guard hide7:guard hide2:guard both:guard cool1:guard").split():
                    arm, ref = item.split(":")
                    k = (str(c.lag), change(c), str(j), tag, arm, ref, drive)
                    add_costs(book[k], getattr(runs[arm], drive)[sl], getattr(runs[ref], drive)[sl])


def setup(book, c, worlds, saved):
    """Match equal additional work by parameter and verify all costs by side."""
    if c.site == 0:
        return
    key = (c.lag, c.old, c.new, c.lead, c.load, c.extra, c.q)
    if c.site == 2:
        require(key not in saved, "duplicate earlier preparation")
        saved[key] = worlds
        return
    first = saved.pop(key)
    for j, (two, seven) in enumerate(zip(first, worlds)):
        for s in "ab":
            for k in ("guard", "keep"):
                idx = (str(c.lag), change(c), str(j), str(c.q), k, s)
                a, b = getattr(two[k], s), getattr(seven[k], s)
                require(sum(t[2]-t[0]-t[1] for t in a) == sum(t[2]-t[0]-t[1] for t in b),
                        "different preparation budget")
                add_costs(book[idx], a, b)


def crosscheck(families, rows):
    count = defaultdict(Counter)
    for members in families.values():
        require(len(members) == 16, "missing alternative materials")
        for c, _, away, ok, bad in members:
            available = {}
            for d, alternative, _, _, _ in members:
                first = Ceiling.distinction(away, alternative)
                available[d.key] = (first >= 13, all(x[3:] == y[3:] for x, y in zip(away, alternative)))
            for name, keys in (
                    ("fixed", [d.key for d, *_ in members if d.old == d.new]),
                    ("durable", [d.key for d, *_ in members if d.old <= d.new]),
                    ("any", list(available))):
                if c.key not in keys:
                    continue
                early = sorted(k for k in keys if available[k][0])
                full = sorted(k for k in keys if available[k][1])
                expected = dict(pair=c.key, family=name, same=int(c.key in early), count=len(early),
                                witness=early[0] if early else "", drain=len(full),
                                last=full[0] if full else "")
                compare(next(rows), expected, "material certificate")
                count[name].update(n=1, same=int(c.key in early), matched=int(bool(early)),
                                   clear_match=int(bool(full)), open=int(not early),
                                   success=ok, wrong=bad, selected_with_match=int(bool(ok and early)),
                                   mismatch=int(ok != int(not early)))
    return [dict(family=k, **v) for k, v in count.items()]


def check(data, lag):
    prefix = "wear"+str(lag)+"_"
    inputs = {name: read(data, prefix+name) for name in
              ("paths", "pin", "hide", "scores", "settings", "bounds", "bills", "timing")}
    order = [(arm, inputs[panel]) for panel, arms in PANELS for arm in arms.split()]
    prices, effort = defaultdict(Counter), defaultdict(Counter)
    decisions = Audit()
    counts, families = defaultdict(Counter), defaultdict(list)
    pending = {}
    for c in grid(lag):
        compare(next(inputs["settings"]), c._asdict(), "calendar")
        worlds = rebuild(c, order, decisions)
        for arm in SCORED:
            outcome = scored(c, worlds, arm)
            compare(next(inputs["scores"]), outcome, "scoring")
            collect(counts, c, arm, outcome, worlds)
            if arm == "guard":
                families[c[1:7]].append((c, worlds[0]["keep"].a, worlds[1]["keep"].a,
                                         outcome["success"], outcome["wrong"]))
        bills(prices, c, worlds)
        setup(effort, c, worlds, pending)
    require(not pending, "unpaired preparation")
    for name, columns, book in (
            ("bills", "lag change away window arm ref side", prices),
            ("timing", "lag change away q arm side", effort)):
        for entry in inputs[name]:
            identity = tuple(entry[field] for field in columns.split())
            compare(entry, book.pop(identity), "costs")
        require(not book, "missing cost group")
    ceiling = crosscheck(families, inputs["bounds"])
    require(all(next(entries, None) is None for entries in inputs.values()), "unconsumed records")
    overview = [dict(change=k, arm=v, **rec) for (k, v), rec in counts.items()]
    return {prefix+"review.csv": write(overview), prefix+"decisions.csv": write(decisions.results()),
            prefix+"ceiling.csv": write(ceiling)}
