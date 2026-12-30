"""Third study. Compare persistent, expiring and single-fault histories."""

from collections import Counter
from itertools import product

from bills import amounts, codes, initial_tail
from cover import csv_text, cycle
from field import json_text
from interleave import (Memory, WARM, WIRES, advice, index, join, judge, use)


RULES = ("base", "locked", "point", "inner", "outer")
ARMS = ("keep", *RULES, "upper")
N = 66


def grid(arm):
    if arm == "dev":
        return ("up",), 24, (12, 16, 20)
    if arm == "test":
        return ("down", "back"), 36, (13, 19, 25, 31)
    raise ValueError("unknown grid")


def schedules(arm):
    patterns, top, limits = grid(arm)
    sizes = tuple(range(top//6, top, top//6))
    for style, wire, axis, probe, phase, reverse in product(
            patterns, WIRES, range(2), range(2), range(2), range(2)):
        lengths = (top, 1, top) + (sizes[::-1] if reverse else sizes) + sizes + (top, 1)
        prefix = cycle(3, style)
        a, b = wire[axis*2:axis*2+2]
        x = (a, b)[probe]
        alt = wire[2-2*axis:4-2*axis]
        jobs = list(prefix)
        ends = []
        for k in lengths:
            jobs.extend([a, b])
            jobs.extend(alt[(i+phase) % 2] for i in range(k))
            jobs.append(x)
            ends.append(len(jobs)-1)
        source = f"{style}-{join(wire)}-{axis}{probe}{phase}{reverse}"
        yield source, wire, tuple(jobs), ends, lengths, limits


def conditions(limits):
    return (("stay", None, False),
            *((f"ttl{k}", k, False) for k in limits), ("once", limits[0], True))


def mechanics(wire, jobs, limit, once):
    saved = [0, 0]
    last = [None, None]
    spent = [False, False]
    resets, out = [], []
    for i, gap in enumerate(jobs):
        j, bit = divmod(wire.index(gap), 2)
        if (last[j] is not None and limit is not None and i - last[j] - 1 >= limit
                and not (spent[j] and once)):
            saved[j] = 0
            spent[j] = True
            resets.append(i)
        out.append(saved[j])
        saved[j] = bit
        last[j] = i
    return tuple(out), resets


class Extension:
    """No board, gap grouping, horizon, or phase input to any proposed rule."""

    def __init__(self):
        self.mem = Memory()
        self.saved = {}
        self.times = {}
        self.positions = []
        self.last_seen = {}

    def positions_for(self, mask, i):
        seen = self.positions[i] if i < len(self.positions) else self.last_seen
        pos, source = max(((seen[y], y) for y in mask if y in seen),
                          default=(-1, None))
        return source, i-pos-1

    def lookup(self, gap, decision):
        mem = self.mem
        if len(decision.votes) == 1:
            mask = decision.votes[0][0]
            self.saved[gap] = (mask, len(mem.past.get(gap, ())))
        act = 0 if mem.habit is None else use(decision.unanimous, mem.habit)
        if decision.state != "X" or gap not in self.saved:
            return [act] * 5, ("-", "-", "-", "-")
        mask, before = self.saved[gap]
        key, k = self.positions_for(mask, len(self.positions))
        point = locked = mem.habit
        good, bad = -1, None
        for i, ((ranks, value), pos) in enumerate(zip(mem.past[gap], self.times[gap])):
            if index(ranks, mask) != key:
                continue
            if i < before:
                locked = value
            _, age = self.positions_for(mask, pos)
            if age == k:
                point = value
            if value != mem.habit:
                good = max(good, age)
            else:
                bad = min(bad, age) if bad is not None else age
        contradiction = bad is not None and good >= bad
        if contradiction:
            inner = outer = point
        else:
            inner = mem.habit ^ int(k <= good)
            outer = mem.habit ^ int(good >= 0 and (bad is None or k < bad))
        return ([act, locked, point, inner, outer],
                (k, good, bad if bad is not None else "inf", int(contradiction)))

    def delete_advice(self, gap, turn):
        history = self.mem.past[gap]
        pairs = zip(history, self.times[gap], strict=True)
        remaining = frozenset(h for h, j in pairs if j != turn)
        verdict = judge(self.mem.recent, remaining).unanimous
        return use(verdict, self.mem.habit)

    def observe(self, gap, choices, times):
        # Verify that sharing the history of recommendations is valid.
        if len({advice(a, d) for a, d in zip(choices, times, strict=True)}) != 1:
            raise ValueError("different local recommendations")
        self.times.setdefault(gap, []).append(len(self.positions))
        self.positions.append(self.last_seen.copy())
        self.last_seen[gap] = len(self.positions)-1
        self.mem.observe(gap, choices[0], times[0])


def play(label, wire, jobs, ends, mode, limit, once):
    all_jobs = WARM + jobs
    output, resets = mechanics(wire, all_jobs, limit, once)
    local = Extension()
    stages, actions, empty, rejected = [], [], [], []
    turn_of = {j: i for i, j in enumerate(ends)}
    for step, gap in enumerate(all_jobs):
        j = step - len(WARM)
        decision = local.mem.inspect(gap)
        choices, report = local.lookup(gap, decision)
        if j == ends[1]:
            cut = 1 - local.delete_advice(gap, ends[0] + len(WARM))
        b = output[step]
        elapsed = [1 if a != b else 4 for a in choices]
        local.observe(gap, choices, elapsed)
        if j >= 0:
            empty.append(int(decision.state == "X"))
            rejected.append(int(report[-1] == 1))
            moves = tuple(1-a for a in choices)
            actions.append(moves)
            if j in turn_of:
                k, good, bad, broken = report
                stages.append(dict(id=label, world=mode, episode=turn_of[j]+1,
                                   need=b, moves=join(moves), state=decision.state,
                                   age=k, g=good, h=bad, conflict=broken))
    need = join(output[len(WARM):])
    paths = {k: join(v) for k, v in zip(RULES, zip(*actions))}
    paths.update(keep="0"*len(jobs), upper=need)
    info = dict(empty=join(empty), rejected=join(rejected), deleted=cut,
                resets=".".join(str(j+1-len(WARM)) for j in resets) or "-")
    return need, paths, stages, info


def hexword(text):
    return format(int(text, 2), f"0{(len(text)+3)//4}x")


def tally(c, need, moves, stops):
    left, target = int(moves, 2), int(need, 2)
    c["worlds"] += 1
    c["items"] += len(moves)
    c["needs"] += target.bit_count()
    c["miss"] += (target & ~left).bit_count()
    c["wrong"] += (left & ~target).bit_count()
    c["perfect"] += left == target
    c["no_need"] += not target
    if stops:
        forecast, wanted = ("".join(s[i] for i in stops) for s in (moves, need))
        c["probe_miss"] += sum(a < b for a, b in zip(forecast, wanted))
        c["probe_wrong"] += sum(a > b for a, b in zip(forecast, wanted))
        c["all_probes"] += forecast == wanted
        c["short_miss"] += forecast[1] < wanted[1]
        c["last_error"] += forecast[-1] != wanted[-1]
        for label, section in (("opening", slice(3)), ("sweep", slice(3, 8)),
                               ("repeat", slice(8, 13)), ("ending", slice(13, 15))):
            c[label] += sum(a != b for a, b in zip(forecast[section], wanted[section]))


def matrix():
    return {k: Counter() for k in ARMS}


class Bill:
    def __init__(self):
        self.choice = matrix()
        self.fees = matrix()
        self.finish = matrix()
        self.tail = initial_tail()

    def add(self, jobs, need, paths, ends):
        root = int(need, 2)
        origin = sum(jobs)
        for name in ARMS:
            a = paths[name]
            tally(self.choice[name], need, a, ends)
            bill = codes(jobs, root ^ int(a, 2), self.tail)
            if name == "keep":
                base = bill
            self.fees[name].update(zip(base, bill))
            self.finish[name][origin + bill[-1]//2+6] += 1

    def data(self):
        drain = {k: dict(latest=max(c), earliest=min(c), total=sum(t*v for t, v in c.items()))
                 for k, c in self.finish.items()}
        return dict(actions=self.choice, fees={k: amounts(c) for k, c in self.fees.items()},
                    end=drain)


def same_prefix(left, right, j):
    # Same raw schedule in the pair. Compare actions and actual own service time.
    observations = []
    for needs, actions in (left, right):
        observations.append(tuple((a, 1 if a == b else 4)
                                  for a, b in zip(actions[:j], needs[:j])))
    return observations[0] == observations[1] and left[0][j] != right[0][j]


def outputs(arm):
    schedule_rows, ledger, ranges = [], [], []
    costs, order, failure, comparisons = {}, {}, {}, {}
    opened, training = {}, Bill()
    for label, wire, jobs, ends, lengths, limits in schedules(arm):
        schedule_rows.append(dict(id=label, gaps=join(jobs),
                                  lengths=".".join(map(str, lengths)),
                                  turns=".".join(str(k+1) for k in ends)))
        states = {}
        for mode, limit, once in conditions(limits):
            need, moves, stages, info = play(label, wire, jobs, ends, mode, limit, once)
            states[mode] = (need, moves)
            ranges.extend(stages)
            ledger.append(dict(id=label, world=mode, need=hexword(need),
                               **{p: hexword(moves[p]) for p in RULES},
                               empty=hexword(info["empty"]), conflict=hexword(info["rejected"]),
                               drop=info["deleted"], resets=info["resets"]))
            key = label.rsplit("-", 1)[0]
            trained = (jobs[:N], need[:N], tuple(moves[p][:N] for p in ARMS))
            if key not in opened:
                opened[key] = trained
                training.add(jobs[:N], need[:N], {p: moves[p][:N] for p in ARMS}, ())
            if mode not in costs:
                costs[mode] = Bill()
            costs[mode].add(jobs, need, moves, ends)
            direction = "desc" if label[-1] == "1" else "asc"
            tab = order.setdefault(mode+"_"+direction, matrix())
            for name in ARMS:
                tally(tab[name], need[N:], moves[name][N:], [i-N for i in ends])
            c = failure.setdefault(mode, Counter())
            c["trials"] += 1
            c["training_diff"] += opened[key] != trained
            c["no_reset"] += info["resets"] == "-"
            c["no_empty"] += "1" not in info["empty"]
            c["empty_events"] += info["empty"].count("1")
            c["empty_last"] += info["empty"][-1] == "1"
            c["conflicting_trials"] += "1" in info["rejected"]
            c["conflicting_lookups"] += info["rejected"].count("1")
            c["last_conflict"] += info["rejected"][-1] == "1"
            c["first_long_wrong"] += moves["base"][ends[0]] != need[ends[0]]
            c["first_short_wrong"] += moves["base"][ends[1]] != need[ends[1]]
            c["drop_rescue"] += (moves["base"][ends[1]] != need[ends[1]]
                                 and str(info["deleted"]) == need[ends[1]])
            c["empty_all_later_x"] += all(entry["state"] == "X" for entry in stages[1:])
        for lim in limits:
            for a, b, i in (("stay", f"ttl{lim}", 0), (f"ttl{lim}", "once", 2)):
                counter = comparisons.setdefault(f"{a}_{b}_{i+1}", Counter())
                counter["pairs"] += 1
                target = ends[i]
                na, ma = states[a]
                nb, mb = states[b]
                for rule in ("keep", *RULES):
                    counter[rule] += same_prefix((na, ma[rule]), (nb, mb[rule]), target)
    result = dict(physical=failure, paired=comparisons, order=order, training=training.data(),
                  full={k: v.data() for k, v in costs.items()})
    return {f"intervals_{arm}.csv": csv_text(schedule_rows),
            f"lifetime_{arm}.csv": csv_text(ledger),
            f"bounds_{arm}.csv": csv_text(ranges),
            f"expiry_{arm}.json": json_text(result)}
