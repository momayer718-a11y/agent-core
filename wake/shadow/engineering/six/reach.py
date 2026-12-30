"""A one-tick difference, admissible actions, and the frontier of passive evidence."""

from collections import Counter, defaultdict
from itertools import product
from typing import NamedTuple

from csvfix import table
from learning import History
from line import Case, Run, dates, first, heat_cost
from local import Keep, Timing
from measures import compare, pretty, tape


class Clear(Timing):
    def shorter(self, service):
        return (self.lead == 0 and service < self.cold or
                self.lead == 1 and service <= self.cold-2)


class Setup(NamedTuple):
    slope: int
    prior: int
    old: int
    heat: int
    shift: int
    focus: int
    word: str


def work():
    words = ["".join(seq) for seq in product("01", repeat=6)]
    for args in product(range(2), range(2), range(3), range(3), range(2), range(2), words):
        yield Setup(*args)


def response(sent, focus, heat, slope):
    cost = list(heat_cost(sent, focus, heat))
    if slope and heat and abs(sent[0]-sent[1]) == 1:
        cost[int(sent[1] > sent[0])] -= 1
    return cost


def play(s, factory, index=0, edit=""):
    times = dates(Case(16, s.prior, s.heat, s.shift, s.focus, s.word))
    devices = None if isinstance(factory, str) else (factory(), factory())
    actual, given = ([], []), ([], [])
    d = s.focus
    for i, due in enumerate(zip(*times)):
        if devices:
            waits = [device.arrival(t-times[j][0]) for j, (device, t) in enumerate(zip(devices, due))]
        else:
            waits = [0, 0]
            if factory == "stop" and 2 <= i < 5:
                waits[d] = 3
        sends = [t+w for t, w in zip(due, waits)]
        heat = s.old if i < 5 else s.heat
        charges = response(sends, d, heat, s.slope)
        view = list(charges)
        if i+1 == index:
            if edit == "swap":
                other = list(sends)
                other[1-d] += 1-2*s.shift
                view[d] = response(other, d, heat, s.slope)[d]
            elif edit == "hide":
                view[d] = None
            else:
                raise ValueError(edit)
        for port in (0, 1):
            end = sends[port]+charges[port]
            actual[port].append((due[port], waits[port], sends[port], end, end))
            given[port].append(view[port])
            if devices:
                devices[port].receipt(view[port])
    return Run(actual, given)


def branches(s, retained):
    yield "now", play(s, "now"), retained
    yield "keep", retained, retained
    yield "stop", play(s, "stop"), retained
    yield "natural", retained, play(s._replace(word="000000"), Keep)
    yield "thermal", retained, play(s._replace(slope=0), Keep)
    at = 6+s.word.index("1") if "1" in s.word else 0
    for arm, policy in (("B", History), ("C", Clear)):
        result = play(s, policy)
        yield arm, result, retained
        yield arm+"hide", play(s, policy, at, "hide"), retained
        yield arm+"swap", play(s, policy, at, "swap"), retained
        stop = release(result, s.focus)
        yield arm+"trigger", play(s, policy, stop-1 if stop else 0, "hide"), retained


def release(result, d):
    return first(i >= 5 and row[1] == 0 and result.rows[d][2][1]
                 for i, row in enumerate(result.rows[d]))


def signals(s, fees, family):
    # All other focal history is determined: personal arrivals and 0,0,3,3,... waits.
    for j in range(5, 12):
        yield family, s.slope, s.prior, s.word[:j-5], fees[:j]


def populations(s):
    yield "free"
    if s.old == s.heat:
        yield "fixed"


def possibilities():
    pool = defaultdict(set)
    for s in work():
        if s.focus == 1:
            continue
        fees = tape(play(s, Keep).read[0])
        for family in populations(s):
            for key in signals(s, fees, family):
                pool[key].add((s.old, s.heat, s.shift))
    return pool


def frontier(s, fees, family, pool):
    if family == "fixed" and s.old != s.heat:
        return (-1, -1)
    sets = [pool[k] for k in signals(s, fees, family)]
    justified = first(all(b for _, _, b in group) for group in sets)
    return (justified+4 if justified else 0, len(sets[-1]))


def options():
    output = []
    for pair, (x, y) in {"aliased": ((2, 0), (1, 1)), "absent": ((0, 0), (0, 1))}.items():
        for r, e, w in product(range(2), range(2), range(4)):
            prices = []
            for h, b in (x, y):
                def cost(wait):
                    a, q = response([wait-e, b], 0, h, r)
                    return [a+wait, q]
                prices.append(dict(world=[h, b], trial=cost(w), keep=cost(3)))
            safe = all(all(a <= b for a, b in zip(item["trial"], item["keep"])) for item in prices)
            clue = prices[0]["trial"][0] != prices[1]["trial"][0]
            output.append(dict(pair=pair, slope=r, early=e, wait=w, prices=prices, safe=safe, clue=clue))
    return output


def summarize(counter, costs, stop, when, shift):
    _, gain, a, b, top, tail, late, late_b, lost, saved, joint, harm, clean = costs
    expected = when+1 if 0 < when < 11 else 0
    counter.update(dict(n=1, stop=int(stop != 0), false_stop=int(stop > 0 and not shift),
                        no_stop=int(stop == 0 and shift), joint=joint, harm=harm, clean=clean,
                        gain=int(gain != 0), save0=a, save1=b, lost=lost, saved=saved,
                        peak0=top, peak1=tail, late0=late, late1=late_b,
                        certified=int(expected != 0), terminal=int(when == 11),
                        early_act=int(stop > 0 and (expected == 0 or stop < expected)),
                        missed_date=int(expected > 0 and (stop == 0 or stop > expected))))


def mask(run, d):
    value = sum((r[1] > 0) << i for i, r in enumerate(run.rows[d]))
    return format(value, "x")


def study():
    pool = possibilities()
    totals = defaultdict(Counter)
    body = []
    keys = []
    for s in work():
        kept = play(s, Keep)
        fee = tape(kept.read[s.focus])
        bounds = {level: frontier(s, fee, level, pool) for level in ("free", "fixed")}
        row = [*s, fee, *bounds["free"], *bounds["fixed"]]
        for arm, result, base in branches(s, kept):
            costs = compare(base, result, s.focus)
            stop = release(result, s.focus)
            if not body:
                keys.append(arm)
            row.extend(mask(result, j) for j in (s.focus, 1-s.focus))
            for family in populations(s):
                name = f"{s.slope}_{family}_{arm}"
                summarize(totals[name], costs, stop, bounds[family][0], s.shift)
        body.append(row)
    header = "slope prior old heat shift focus word service free count fixed stable_count "
    header += " ".join(k+suffix for k in keys for suffix in ("_x", "_y"))
    return {"classes.csv": table(header, body),
            "limits.json": pretty(dict(totals=totals, options=options()))}


if __name__ == "__main__":
    print(study()["limits.json"], end="")
