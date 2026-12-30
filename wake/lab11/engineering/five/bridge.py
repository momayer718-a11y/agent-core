"""Successive handoffs. Score eight generations, then close each finite orbit."""

from collections import Counter
import json
import sys

from memory import Local, Script
from mill import WINDOW, lessons, serve, visible
from study import first_diff, pairs, require, word

N = 6
LENGTH = 2*N
STEP = WINDOW*LENGTH
ROUNDS = 8
POLICIES = ("go", "wait", "wrong", "freeze", "gross", "inside", "gross_shift", "inside_shift")


def summary(trial, base):
    side = []
    for line, ref in zip(trial, base, strict=True):
        times = [j.done-j.at for j in line]
        side.append((sum(times), max(times), sum(t > 4 for t in times),
                     sum(j.done > k.done for j, k in zip(line, ref)),
                     sum(j.done < k.done for j, k in zip(line, ref)),
                     sum(j.submit-j.at for j in line)))
    return tuple(side)


def indicators(values, base, copies):
    saved = []
    penalties = []
    for s, b in zip(values, base):
        saved.append(copies*b[0]-s[0])
        penalties.append(s[1] > b[1] or s[2] > copies*b[2])
    joint = min(saved) > 0 and not any(penalties)
    harm = min(saved) < 0 or any(penalties)
    return joint, harm, sum(saved), min(saved) < 0 < max(saved) and sum(saved) <= 0


class Block:
    def __init__(self, jobs, ordinary):
        self.jobs = jobs
        self.stats = summary(jobs, ordinary)
        self.actions = tuple(tuple(j.submit-j.at for j in line[:N]) for line in jobs)
        self.cost = tuple(tuple(j.done-j.at for j in line[:N]) for line in jobs)
        for i, line in enumerate(jobs):
            require(len(line) == LENGTH, "partial generation")
            for j, entry in enumerate(line):
                require(entry.at == ordinary[i][j].at and entry.done == entry.start+1
                        and entry.at <= entry.submit <= entry.start, "changed work")
                require(entry.submit-entry.at == self.actions[i][j % N]
                        and entry.done-entry.at == self.cost[i][j % N], "nonperiodic pair")
        require(all(a.start != b.start for a, b in zip(*jobs)), "concurrent service")

    def transmit(self, inside):
        # Rebase both time stamps by the same whole generation. Only the
        # inside convention deducts the participant's own earlier choice.
        return tuple(tuple((j.at-STEP, j.done-STEP-(j.submit-j.at if inside else 0))
                           for j in line) for line in self.jobs)


class Arena:
    def __init__(self, a, b, phase, reset):
        self.config = (a, b), reset, phase, LENGTH, LENGTH
        self.base = serve(*self.config)
        self.actions = {}
        self.readings = {}
        self.immediate = self.store(self.base)

    def store(self, jobs):
        now = Block(jobs, self.base)
        reused = self.actions.setdefault(now.actions, now)
        require(reused.jobs == jobs, "non-unique physical outcome")
        return reused

    def inherit(self, history):
        if history not in self.readings:
            readers = tuple(Local(past) for past in history)
            jobs = serve(*self.config, readers)
            self.readings[history] = self.store(jobs)
        return self.readings[history]

    def fixed(self, actions):
        if actions not in self.actions:
            actors = tuple(Script(seq+seq, "budget") for seq in actions)
            self.store(serve(*self.config, actors))
        return self.actions[actions]

    def rotate(self, seq):
        shifted = []
        for block in seq:
            new = self.fixed(tuple(bits[-1:]+bits[:-1] for bits in block.actions))
            require(all(a[5] == b[5] for a, b in zip(block.stats, new.stats)), "outside budget")
            shifted.append(new)
        return shifted

    def generations(self, start, inside, transitions):
        order = []
        index = {}
        current = start
        while current.actions not in index:
            require(len(index) < 2**(2*N), "orbit bound")
            index[current.actions] = len(order)
            order.append(current)
            later = self.inherit(current.transmit(inside))
            key = (inside, current.actions)
            require(transitions.setdefault(key, later.actions) == later.actions, "successor")
            current = later
        offset = index[current.actions]
        check = self.inherit(current.transmit(inside))
        require(check.actions == transitions[inside, current.actions], "cycle mismatch")
        cycle = order[offset:]
        length = len(cycle)
        quiet = length > 1 and len({block.cost for block in cycle}) == 1
        seq = (order + cycle*ROUNDS)[:ROUNDS]
        return seq, offset, length, quiet


def total(seq, base):
    # Include the initial two ordinary rounds. Each generation also has two rounds.
    rows = []
    for k in (0, 1):
        data = [base.stats[k]]+[item.stats[k] for item in seq]
        rows.append(tuple(max(col) if i == 1 else sum(col)
                          for i, col in enumerate(zip(*data))))
    return rows


def score(record, seq, base):
    by_round = []
    for index, block in enumerate(seq):
        joint, harm, _, _ = indicators(block.stats, base.stats, 1)
        by_round.append(joint)
        record["joint"][index] += int(joint)
        record["harmed"][index] += int(harm)
    values = total(seq, base)
    ok, hurt, net, transfer = indicators(values, base.stats, ROUNDS+1)
    slow = sum(z[3] for z in values)
    record["all"].update(dict(
        runs=1, jobs=2*LENGTH*(ROUNDS+1), joint=int(ok), harmed=int(hurt),
        item_safe=int(not slow), transfer=int(transfer), saved=net, slower=slow,
        net_but_harm=int(net > 0 and hurt), outside=sum(z[5] for z in values),
        late=sum(z[2] for z in values), worst_sum=sum(z[1] for z in values),
        lost_later=int(by_round[0] and not all(by_round)), every=int(all(by_round))))
    return ok, by_round


def new_report():
    return dict(scores={k: dict(all=Counter(), joint=[0]*ROUNDS, harmed=[0]*ROUNDS)
                        for k in POLICIES},
                orbits={k: dict(shape=Counter(), counts=Counter()) for k in ("gross", "inside")},
                perfect=Counter(), contrast=Counter(), fork=Counter(), effect=Counter())


def timing(a, b, choices):
    for i, (x, y) in enumerate(zip(a, b, strict=True)):
        if x is not y:
            tick = first_diff(x.jobs, y.jobs, choices)
            if tick != "-":
                return str(i*STEP+int(tick))
    return "-"


def perfect(block, base):
    meets = 0
    for i, (a, b) in enumerate(zip(*base.jobs)):
        if a.at == b.at:
            meets += 1
            if any(block.actions[j][i % N] != int(row.done == max(a.done, b.done))
                   for j, row in enumerate((a, b))):
                return False
        elif any(actions[i % N] for actions in block.actions):
            return False
    return meets > 0


def trace(tag, a, b, phase, reset, donor, prefix, lesson, sequences):
    def actual(line, offset):
        return [[v+offset for v in job] for job in line]
    generations = {}
    for convention in ("gross", "inside"):
        generations[convention] = [[actual(line, j*STEP) for line in term.jobs]
                                   for j, term in enumerate(sequences[convention])]
    return dict(tag=tag, words=[word(a), word(b)], phase=phase, target=reset, source=donor,
                prefix=prefix, handed=lesson, runs=generations)


def population(reset, examples):
    reports = {str(d): new_report() for d in (0, 3)}
    for a, b, phase in pairs(N):
        arena = Arena(a, b, phase, reset)
        base = arena.immediate
        prior, records, _ = lessons((a, b), reset, phase)
        require(summary(prior, prior) == base.stats, "warm cost")
        home, away = (arena.inherit(records[m]) for m in ("home", "away"))
        wrong = arena.inherit(records["wrong"])
        fixed = arena.fixed(((1,)*N, (1,)*N))
        transitions = {}
        for source, donor, initial in (("home", reset, home), ("away", 3-reset, away)):
            report = reports[str(donor)]
            seq = dict(go=[base]*ROUNDS, wait=[fixed]*ROUNDS,
                       wrong=[wrong]*ROUNDS, freeze=[initial]*ROUNDS)
            orbit = {}
            for k in ("gross", "inside"):
                path, offset, size, quiet = arena.generations(initial, k == "inside", transitions)
                orbit[k] = (size, quiet)
                seq[k] = path
                seq[k+"_shift"] = arena.rotate(path)
                report["orbits"][k]["shape"][f"{offset}/{size}"] += 1
                report["orbits"][k]["counts"].update(
                    dict(fixed=int(size == 1), cycle=int(size > 1),
                         quiet_cycle=int(quiet), fixed_from_start=int(not offset and size == 1)))
            flags = {k: score(report["scores"][k], v, base) for k, v in seq.items()}
            full, door = seq["gross"], seq["inside"]
            require(full[0] is door[0], "initial difference")
            fork, effect = timing(full, door, True), timing(full, door, False)
            require(fork != "-" or effect == "-", "completion before a fork")
            report["fork"][fork] += 1
            report["effect"][effect] += 1
            good, other = flags["gross"][0], flags["inside"][0]
            report["contrast"].update(dict(first_divergence=int(fork != "-"),
                                           outcome_change=int(effect != "-"),
                                           only_gross=int(good and not other),
                                           only_inside=int(other and not good), both=int(good and other)))
            selected = perfect(initial, base)
            if selected:
                report["perfect"].update(dict(
                    cases=1, full_stable=int(all(x is initial for x in full)),
                    inside_stops=int(door[1] is base),
                    lost_next=int(flags["inside"][1][0] and not flags["inside"][1][1]),
                    same_return=int(door[1].cost == initial.cost)))
            if reset == 3 and donor == 0:
                qualifies = dict(
                    all_clear=selected,
                    rescued=flags["freeze"][0] and not indicators(home.stats, base.stats, 1)[0],
                    lost=not flags["freeze"][0] and indicators(home.stats, base.stats, 1)[0],
                    full_faded=flags["gross"][1][0] and not all(flags["gross"][1]))
            elif reset == 3:
                qualifies = dict(double=any(x and y for x, y in zip(*initial.actions)))
            elif donor == 0:
                qualifies = dict(silent=orbit["inside"][1])
            else:
                qualifies = {}
            for tag, pick in qualifies.items():
                if pick and tag not in examples:
                    examples[tag] = trace(tag, a, b, phase, reset, donor, prior, records[source], seq)
    return reports


def tighter(reset):
    counts = Counter()
    example = None
    for a, b, phase in pairs(N):
        if phase or a[0] or b[0]:
            continue
        old, choices, views = [], [], []
        for late in (0, 1):
            words = (a*3, b*2+(late,)+b[1:])
            prefix = serve(words, reset, phase, 0, LENGTH)
            old.append(prefix)
            pair = []
            for wait in (0, 1):
                actors = (Script([wait]+[0]*(N-1), "one"), Script([0]*N, "go"))
                suffix = serve(words, reset, phase, LENGTH, N, actors)
                pair.append(tuple(p+s for p, s in zip(prefix, suffix)))
            prefer_wait = indicators(summary(pair[1], pair[0]), summary(pair[0], pair[0]), 1)[0]
            prefer_now = indicators(summary(pair[0], pair[1]), summary(pair[1], pair[1]), 1)[0]
            choices.append((prefer_wait, prefer_now))
            views.append([[rows[LENGTH].done-rows[LENGTH].at for rows in trial] for trial in pair])
        require(old[0] == old[1], "physical prefix")
        counts.update(dict(pairs=1, same_prefix=1, opposite=int(choices[0][0] and choices[1][1])))
        if example is None:
            example = dict(words=[word(a), word(b)], costs=views, choices=choices)
    return dict(counts=counts, example=example)


def run():
    examples = {}
    data = {str(r): dict(sources=population(r, examples), challenge=tighter(r)) for r in (0, 3)}
    return data, examples


def line(row):
    return json.dumps(row, sort_keys=True, separators=(",", ":"))+"\n"


if __name__ == "__main__":
    results, notes = run()
    sys.stdout.write(line(results))
    for label in sorted(notes):
        sys.stderr.write(line(notes[label]))
