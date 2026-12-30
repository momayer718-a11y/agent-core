"""A nonperiodic fork with a second possible cost law, including later decisions."""

from collections import Counter, defaultdict
from itertools import product

from arena import Scene, Trace, first_waits, view
from costs import account, facts, word, score, METRICS
from experiment import table, tally
from local import learn, fixed, mismatch, immediate, erase


def families():
    ranges = (("memory", "latent"), (0, 1), (0, 1), (0, 1), range(2, 6), range(7, 10),
              range(4, 8), range(-1, 3))
    for k, (gate, o, phase, p, g, h, d, delta) in enumerate(product(*ranges)):
        t = o + 2*g + h
        u = t + d
        dates = ((o, o+g, o+g+h, t, u), (o, o+g, t+delta, u))
        scene = Scene(f"N{k:04d}", gate, phase, dates if p == 0 else dates[::-1])
        params = {"case": scene.key, "gate": gate, "origin": o, "phase": phase, "who": p,
                  "g": g, "h": h, "d": d, "offset": delta, "at": t, "u": u,
                  "a": word(scene.arrivals[0]), "b": word(scene.arrivals[1])}
        yield scene, params


MODES = {"now": immediate, "fixed": fixed, "erase": erase, "mismatch": mismatch,
         "learn": learn, "pulse": immediate, "skip": learn}


def trial(scene, p, mode, *, cut=False, rotate=None):
    """Only the host can override a single choice or clear the physical mark."""
    choices, starts = ([], []), ([], [])
    dates = scene.arrivals
    pending = defaultdict(list)
    releases = defaultdict(list)
    for side, seq in enumerate(dates):
        for j, t in enumerate(seq):
            releases[t].append((side, j))
    queue, collisions, blocked = [], [], []
    prev, ready = None, 0
    u = dates[p][-1]
    size = sum(map(len, dates))
    for t in range(u + 2*size + 2):
        if t == u and cut:
            if sum(map(len, starts)) != size-2 or queue or t < ready:
                raise ArithmeticError("cannot intervene on a busy floor")
            prev = None
        for q, j in releases[t]:
            if rotate is not None:
                move = rotate[q][j]
            else:
                move = MODES[mode](dates[q][:j+1], tuple(k+1 for k in starts[q]),
                                   tuple(choices[q]))
                if q == p and j == 3 and mode in ("skip", "pulse"):
                    move = int(mode == "pulse")
            if not j and move:
                raise ValueError("first action changed")
            choices[q].append(move)
            pending[t+move].append(q)
        entering = pending[t]
        if len(entering) == 2:
            if len(set(entering)) != 2:
                raise ArithmeticError("same party overtook")
            entering.sort(key=lambda q: (q + t + scene.phase) % 2)
            penalty = 2 if prev is not None and t-prev <= 5 else int(scene.gate == "memory")
            prev = t
            collisions.append(t)
            ready = max(ready, t + penalty)
        queue.extend(entering)
        if t < ready:
            blocked.append(t)
        elif queue:
            starts[queue.pop(0)].append(t)
            if sum(map(len, starts)) == size:
                return Trace(tuple(map(tuple, choices)), tuple(map(tuple, starts)),
                             tuple(collisions), tuple(blocked))
    raise ArithmeticError("incomplete trial")


def contrast(scene, p, left, right):
    """Compare the right arm to the left, recording both directions."""
    a, b = account(scene, left)[0], account(scene, right)[0]
    ds = tuple(tuple(x-y for x, y in zip(r, s)) for r, s in zip(left.starts, right.starts))
    one = score(a, b, min(map(min, ds)) < 0)
    opp = score(b, a, max(map(max, ds)) > 0)
    return {"focal": ds[p][3], "later_own": ds[p][-1], "later_other": ds[1-p][-1],
            "win": one[0], "reverse": opp[0], "hurt": one[2], "net": one[-1],
            "paid_gain": int(ds[p][3] < 0 and ds[1-p][-1] > 0 and one[0])}


def variations(moves):
    for i in range(1, len(moves)):
        yield (0,) + moves[i:] + moves[1:i]


def shifted(scene, p, ref, base_stats, source):
    cache, bits = {}, Counter()
    net = 0
    for i, policy in enumerate(product(*map(variations, source.waits))):
        if policy not in cache:
            tr = trial(scene, p, "now", rotate=policy)
            cache[policy] = facts(scene, tr, ref, base_stats)[0]
        entry = cache[policy]
        for name in METRICS[:-1]:
            bits[name] |= entry[name] << i
        net += entry["net"]
    row = {"case": scene.key, "n": i+1, "unique": len(cache), "net": net}
    for name, value in bits.items():
        row[name] = value.bit_count()
        row[name + "_bits"] = "x" + format(value, "x")
    return row


COMPARE = {"only": ("now", "pulse"), "live": ("skip", "learn"),
           "ordinary": ("now", "learn"), "reset": ("cut_now", "cut_pulse"),
           "adaptive_reset": ("cut_skip", "cut_learn")}


def new_study():
    output = defaultdict(list)
    results = defaultdict(lambda: defaultdict(Counter))
    archive = {}
    for scene, info in families():
        p, t = info["who"], info["at"]
        arms = {m: trial(scene, p, m) for m in MODES}
        for m in ("now", "pulse", "learn", "skip"):
            arms["cut_" + m] = trial(scene, p, m, cut=True)
            sample = arms["cut_" + m]
            if (sample.waits != arms[m].waits or
                    any(x[:-1] != y[:-1] for x, y in zip(sample.starts, arms[m].starts))):
                raise ArithmeticError("reset touched a choice or past work")
        ref = arms["now"]
        base_stats = account(scene, ref)[0]
        for name, data in arms.items():
            row = facts(scene, data, ref, base_stats)[0]
            output[scene.gate + "_runs"].append({"arm": name, **row})
            tally(results[scene.gate], name, row)
        output["shift"].append(shifted(scene, p, ref, base_stats, arms["learn"]))
        actual = arms["learn"]
        dates, ends, past = view(scene, actual, p, 3)
        head = {"first_here": int(first_waits(scene, actual) == [(t, p, 3)]),
                "local_dates": word(dates), "local_returns": word(ends),
                "local_actions": "w" + "".join(map(str, past))}
        notes = info | head
        for test, (first, second) in COMPARE.items():
            values = contrast(scene, p, arms[first], arms[second])
            notes.update({test + "_" + k: v for k, v in values.items()})
        output["cases"].append(notes)
        group = tuple(info[k] for k in ("gate", "origin", "phase", "who", "g", "h", "d"))
        if info["offset"] == 0:
            archive[group] = notes
        elif info["offset"] == 1:
            twin = archive.pop(group)
            same = int(all(twin[k] == notes[k] for k in head if k.startswith("local_")))
            pair = {"gate": scene.gate, "together": twin["case"], "next": scene.key,
                    "same_prefix": same}
            for name in COMPARE:
                wins = twin[name + "_win"]
                rev = notes[name + "_reverse"]
                pair[name + "_left"] = wins
                pair[name + "_right"] = rev
                pair[name + "_oppose"] = wins * rev * same
            output["pairs"].append(pair)
    if len(output["cases"]) != 3072 or archive:
        raise ArithmeticError("missing scenes")
    for gate, by_arm in results.items():
        for arm, totals in by_arm.items():
            output["totals"].append({"gate": gate, "arm": arm, **totals})
    return {"new_" + name + ".csv": table(rows) for name, rows in output.items()}
