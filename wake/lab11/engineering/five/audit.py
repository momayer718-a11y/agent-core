"""Independent finite enumeration by cyclic bit masks and closed-form costs.

No simulation, scorekeeping or rendering module is imported here.
"""

from collections import Counter
from functools import lru_cache
from itertools import product
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ZERO = (0, 0)
SIDES = (0, 1)


def require(condition, info):
    if not condition:
        raise AssertionError(info)


def compare(disk, expected, path):
    """Compare exact types and key sets, including zero counts."""
    if isinstance(expected, dict):
        require(type(disk) is dict and disk.keys() == expected.keys(), (path, "keys"))
        return sum(compare(disk[k], v, path+"/"+k) for k, v in expected.items())
    if isinstance(expected, (tuple, list)):
        require(type(disk) is list and len(disk) == len(expected), (path, "length"))
        return sum(compare(a, b, path+"/"+str(j))
                   for j, (a, b) in enumerate(zip(disk, expected, strict=True)))
    require(type(expected) is type(disk) and expected == disk, (path, disk, expected))
    return 1


def bits(w):
    return sum(x << j for j, x in enumerate(w))


def letters(w):
    return "".join(map(str, w))


def rotate(m, s, n):
    return ((m << s) & ((1 << n)-1)) | (m >> (n-s))


def templates(n):
    values = tuple(product(SIDES, repeat=n))
    return product(values, values, SIDES)


def groups(w):
    # Window length cancels in equality comparisons of the two intervals.
    keys = [(w[j-1]-w[j-2], w[j]-w[j-1]) for j in range(len(w))]
    return tuple(bits([int(a == x) for a in keys]) for x in sorted(set(keys)))


groups = lru_cache(None)(groups)


def learner(w, durations):
    classes = Counter()
    if not durations:
        return 0, {"empty": len(w)}
    selected = 0
    hi = max(durations)
    if min(durations) == hi:
        return 0, {"flat": len(w)}
    for part in groups(w):
        values = {t for j, t in enumerate(durations) if part & (1 << j)}
        if values == {hi}:
            selected |= part
            name = "yield"
        else:
            name = "mixed" if len(values) > 1 else "lower"
        classes[name] += part.bit_count()
    return selected, dict(classes)


learner = lru_cache(None)(learner)


class Model:
    def __init__(self, x, y, phase, cost):
        self.w = x, y
        self.a, self.b = bits(x), bits(y)
        self.n = n = len(x)
        self.p, self.c = phase, cost
        self.all = (1 << n)-1
        self.meet = self.all ^ self.a ^ self.b
        self.follows = tuple((j+phase) % 2 for j in range(n))
        self.cache = {}
        self.origin = self.prior(cost, self.meet)
        self.old = {"home": self.origin, "away": self.prior(3-cost, self.meet),
                    "wrong": self.prior(cost, self.all ^ self.meet)}
        self.old["left"] = self.old["away"][0], self.origin[1]
        self.old["right"] = self.origin[0], self.old["away"][1]
        self.old["erase"] = (), ()
        self.identity = [letters(x), letters(y), phase]

    def prior(self, cost, matches):
        return tuple(tuple(1+(cost+(self.follows[j] ^ k))*((matches >> j) & 1)
                           for j in range(self.n)) for k in SIDES)

    def physical(self, delay):
        if delay not in self.cache:
            u, v = delay
            # Arrival offset and outside wait are single bits. The low bit of
            # submission is XOR and the high bit is AND. Both must coincide.
            low = self.a ^ u ^ self.b ^ v
            high = (self.a & u) ^ (self.b & v)
            meet = self.all ^ (low | high)
            door = self.prior(self.c, meet)
            whole = tuple(tuple(t+((delay[k] >> i) & 1) for i, t in enumerate(row))
                          for k, row in enumerate(door))
            self.cache[delay] = (whole, door, meet)
        return self.cache[delay]

    def strategy(self, experience):
        return tuple(learner(w, t)[0] for w, t in zip(self.w, experience))

    def conflict(self, action, reference, first=0):
        turn = self.physical(action)[0]
        other = self.physical(reference)[0]
        issue = []
        events = []
        for k in SIDES:
            places = action[k] ^ reference[k]
            if places:
                j = (places & -places).bit_length()-1
                issue.append(12*j+self.w[k][j])
            for j, (a, b) in enumerate(zip(turn[k], other[k])):
                if a != b:
                    events.append(12*j+self.w[k][j]+min(a, b))
                    break
        return tuple(str(24*self.n+first+min(items)) if items else "-" for items in (issue, events))


def row_totals(durations):
    return sum(durations), max(durations), sum(t > 4 for t in durations)


def side_metrics(m, actions):
    rows = []
    turns = m.physical(actions)[0]
    for k in SIDES:
        now = turns[k]
        was = m.origin[k]
        base, peak, late = row_totals(was)
        total, slow, fines = row_totals(now)
        delta = tuple(a-b for a, b in zip(now, was))
        wait = actions[k].bit_count()
        loss = total > base or slow > peak or fines > late
        rows.append(dict(jobs=3*m.n, service=3*m.n, total=2*base+total, outside=wait,
                         queue=2*base+total-3*m.n-wait, worst_sum=max(peak, slow),
                         late=2*late+fines, slower=sum(t > 0 for t in delta),
                         faster=sum(t < 0 for t in delta), saved=base-total,
                         better=int(total < base and not loss), harmed=int(loss),
                         tail_up=int(slow > peak), late_up=int(fines > late)))
    return rows


def count_actions(m, report, actions, why):
    a, b = actions
    rows = side_metrics(m, actions)
    hold, result = m.conflict(actions, ZERO)
    vals = [r["saved"] for r in rows]
    net = sum(vals)
    ok = all(r["better"] for r in rows)
    harm = any(r["harmed"] for r in rows)
    safe = not any(r["slower"] for r in rows)
    ties = m.physical(actions)[2]
    counts = dict(runs=1, joint=int(ok), harmed=int(harm), neither=int(not (ok or harm)),
                  item_safe=int(safe), joint_safe=int(ok and safe), net_gain=int(net > 0),
                  net_but_harm=int(net > 0 and harm), transfer=int(min(vals) < 0 < max(vals) and net <= 0),
                  unchanged=int(result == "-"), never_wait=int(a+b == 0),
                  wait_no_effect=int(a+b > 0 and result == "-"), both_wait=int(bool(a & b)),
                  double_windows=(a & b).bit_count(), arrival_ties=m.meet.bit_count(),
                  opened=(m.meet & ~ties).bit_count(), created=(ties & ~m.meet).bit_count())
    report["counts"].update(counts)
    for k in SIDES:
        report["sides"][k].update(rows[k])
    report["action"][hold] += 1
    report["effect"][result] += 1
    for reasons in why:
        report["reasons"].update(reasons)
    return ok, harm, net, safe


def counted_study(n, cost):
    names = ("go", "wait", "erase", "away", "home", "wrong", "left", "right")
    shifted = ("home", "away")
    arms = {k: dict(counts=Counter(), sides=[Counter(), Counter()], reasons=Counter(),
                    action=Counter(), effect=Counter()) for k in (*names, "home_rotate", "away_rotate")}
    swaps = {k: dict(counts=Counter(), fork=Counter(), effect=Counter())
             for k in ("away", "left", "right", "wrong", "erase")}
    work = {k: Counter() for k in ("prefix", "away", "wrong")}
    concrete, empty = set(), set()
    examples = {}
    for x, y, p in templates(n):
        m = Model(x, y, p, cost)
        for label, source in (("prefix", "home"), ("away", "away"), ("wrong", "wrong")):
            # Two complementary donors have the same tie mask. Both real
            # donor worlds are charged, even though each contributes one side.
            repeats = 4 if source == "wrong" else 2
            for t in m.old[source]:
                work[label].update(dict(jobs=repeats*n, outside=0, total=sum(t)*repeats,
                                        late=repeats*sum(h > 4 for h in t)))
        for w in m.w:
            for j in range(n):
                cue = (w[j-1]-w[j-2], w[j]-w[j-1]) if j >= 2 else None
                empty.add((j, w[j], cue))
        actions = {"go": ZERO, "wait": (m.all, m.all)}
        grades = {}
        for name in names:
            if name in m.old:
                data = m.old[name]
                if name != "erase":
                    concrete.update(zip(m.w, data))
                actions[name] = m.strategy(data)
                why = [learner(w, t)[1] for w, t in zip(m.w, data)]
            else:
                why = [{name: 2*n}]
            grades[name] = count_actions(m, arms[name], actions[name], why)
        for k in shifted:
            for s in range(1, n):
                shifted_pair = tuple(rotate(v, s, n) for v in actions[k])
                count_actions(m, arms[k+"_rotate"], shifted_pair, [{"shift": 2*n}])
        ok, hurt, saved, no_rise = grades["home"]
        for label, stat in swaps.items():
            good, bad, net, _ = grades[label]
            act, event = m.conflict(actions[label], actions["home"])
            stat["fork"][act] += 1
            stat["effect"][event] += 1
            stat["counts"].update(dict(
                runs=1, decision_changed=int(act != "-"), result_changed=int(event != "-"),
                gained=int(not ok and good), lost=int(ok and not good), kept=int(ok and good),
                neither=int(not (ok or good)), new_harm=int(bad and not hurt),
                cleared_harm=int(hurt and not bad), saved_difference=net-saved))
        good, bad, _, _ = grades["away"]
        flags = dict(gain=good and not ok, loss=ok and not good, harm=hurt, away_harm=bad,
                     cost_shift=hurt and saved == 0, joint_despite_damage=ok and not no_rise)
        for tag in flags:
            if flags[tag]:
                examples.setdefault(tag, m.identity)
    decisions = (2*4**n)*6*(2*n)
    distinct = len(concrete)*n+len(empty)
    return dict(arms=arms, swaps=swaps, work=work, first_examples=examples,
                packets=dict(decisions=decisions, distinct=distinct,
                             repeated=decisions-distinct, disagreements=0))


def twin_answer(n, cost, actual_prefix=False):
    # Earliest item is left, paired either with a simultaneous item or
    # with an item one tick later. Apply each of the two choices once.
    size = 4**(n-1)
    costs = [[[1+cost, 2+cost], [2, 1]], [[1, 1], [2+cost, 2+cost]]]
    counts = dict(pairs=size, opposite=size if cost else 0)
    if actual_prefix:
        counts["same_prefix"] = size
        example = dict(words=["0"*n]*2, costs=costs, choices=[[bool(cost), False], [False, True]])
    else:
        counts["identical"] = size
        example = dict(left="0"*n, partners=["0"*n, "1"+"0"*(n-1)], costs=costs,
                       incoming=[[12*i, 12*i+1+i%2] for i in range(2*n)])
    return dict(counts=counts, example=example)


def orbit(m, initial, field):
    # Find cycle parameters with two cursors, independently from recording
    # the first visit to every state. Field 0 measures all time, 1 inside.
    def step(mask):
        return m.strategy(m.physical(mask)[field])

    slow = step(initial)
    fast = step(slow)
    bound = 2**(2*m.n)
    walked = 1
    while slow != fast:
        slow, fast = step(slow), step(step(fast))
        walked += 1
        require(walked <= bound, "no orbit")
    slow = initial
    lead = 0
    while slow != fast:
        slow, fast = step(slow), step(fast)
        lead += 1
    turns = {m.physical(slow)[0]}
    fast = step(slow)
    length = 1
    while fast != slow:
        turns.add(m.physical(fast)[0])
        fast = step(fast)
        length += 1
    require(lead+length <= bound, "orbit size")
    plan = [initial]
    for _ in range(7):
        plan.append(step(plan[-1]))
    return plan, lead, length, length > 1 and len(turns) == 1


def generation(m, mask):
    rows = []
    for w, old in zip(m.physical(mask)[0], m.origin):
        rows.append((*row_totals(w), sum(x > y for x, y in zip(w, old))))
    return rows


def outcome(rows, ordinary, multiplier):
    savings = [(base[0]*multiplier-item[0])*2 for base, item in zip(ordinary, rows)]
    harmed = (min(savings) < 0 or
              any(v[1] > b[1] or v[2] > multiplier*b[2] for v, b in zip(rows, ordinary)))
    joint = min(savings) > 0 and not harmed
    shifted = min(savings) < 0 < max(savings) and sum(savings) <= 0
    return joint, harmed, shifted, sum(savings)


def sequence_score(m, metrics, plan, book):
    ordinary = metrics[ZERO][0]
    steps = []
    served = [ordinary]
    for i, mask in enumerate(plan):
        if mask not in metrics:
            new = generation(m, mask)
            metrics[mask] = new, outcome(new, ordinary, 1)
        rows, (joint, hurt, _, _) = metrics[mask]
        served.append(rows)
        steps.append(joint)
        book["joint"][i] += int(joint)
        book["harmed"][i] += int(hurt)
    # Each six-window tape is executed exactly twice. Summing over one
    # copy preserves order comparisons, but not extensive quantities.
    whole = []
    for k in SIDES:
        a, b, c, d = zip(*(r[k] for r in served))
        whole.append((sum(a), max(b), sum(c), sum(d)))
    joint, hurt, shifted, net = outcome(whole, ordinary, len(served))
    slow = 2*sum(r[3] for r in whole)
    book["all"].update(dict(
        runs=1, jobs=len(served)*4*m.n, joint=int(joint), harmed=int(hurt),
        item_safe=int(slow == 0), transfer=int(shifted), saved=net, slower=slow,
        net_but_harm=int(net > 0 and hurt), outside=2*sum((a.bit_count()+b.bit_count()) for a, b in plan),
        late=2*sum(r[2] for r in whole), worst_sum=sum(r[1] for r in whole),
        lost_later=int(steps[0] and False in steps), every=int(False not in steps)))
    return joint, steps


def journal(m, donor, tag, plans):
    def physical(delay, position):
        rows = []
        durations = m.physical(delay)[0]
        for k in SIDES:
            row = []
            for j in range(12):
                i = j % 6
                at = 144*position+12*j+m.w[k][i]
                end = at+durations[k][i]
                row.append([at, at+((delay[k] >> i) & 1), end-1, end])
            rows.append(row)
        return rows
    prefix = physical(ZERO, 0)
    handed = []
    for k, t in enumerate(m.prior(donor, m.meet)):
        handed.append([[at[0], at[0]+t[j % 6]] for j, at in enumerate(prefix[k])])
    stream = {key: [physical(u, j+1) for j, u in enumerate(plans[key])]
              for key in ("gross", "inside")}
    return dict(tag=tag, words=m.identity[:2], phase=m.p, target=m.c, source=donor,
                prefix=prefix, handed=handed, runs=stream)


def independent_transfer(cost, notes):
    arms = ("go", "wait", "freeze", "wrong", "gross", "inside", "gross_shift", "inside_shift")
    tables = {}
    for source in (0, 3):
        scores = {k: dict(all=Counter(), joint=[0]*8, harmed=[0]*8) for k in arms}
        cycles = {k: dict(counts=Counter(), shape=Counter()) for k in ("gross", "inside")}
        tables[str(source)] = dict(scores=scores, orbits=cycles, perfect=Counter(), contrast=Counter(),
                                   fork=Counter(), effect=Counter())
    for a, b, p in templates(6):
        m = Model(a, b, p, cost)
        metrics = {ZERO: (generation(m, ZERO), (False, False, False, 0))}
        home = m.strategy(m.origin)
        mask_second = (m.meet & bits(m.follows), m.meet & ~bits(m.follows))
        for source in (0, 3):
            report = tables[str(source)]
            select = m.strategy(m.prior(source, m.meet))
            plans = dict(go=[ZERO]*8, wait=[(63, 63)]*8, freeze=[select]*8,
                         wrong=[m.strategy(m.old["wrong"])]*8)
            for field, method in enumerate(("gross", "inside")):
                plan, start, period, quiet = orbit(m, select, field)
                stat = report["orbits"][method]
                stat["shape"][str(start)+"/"+str(period)] += 1
                stat["counts"].update(dict(fixed=int(period == 1), cycle=int(period != 1),
                                           quiet_cycle=int(quiet),
                                           fixed_from_start=int(start == 0 and period == 1)))
                plans[method] = plan
                plans[method+"_shift"] = [(rotate(x, 1, 6), rotate(y, 1, 6)) for x, y in plan]
            status = {k: sequence_score(m, metrics, seq, report["scores"][k])
                      for k, seq in plans.items()}
            fork, event = "-", "-"
            for j, (x, y) in enumerate(zip(plans["gross"], plans["inside"])):
                if x != y:
                    u, v = m.conflict(x, y, first=144*j)
                    if fork == "-":
                        fork = u
                    if event == "-":
                        event = v
            report["fork"][fork] += 1
            report["effect"][event] += 1
            ok, gross = status["gross"]
            fine, inside = status["inside"]
            report["contrast"].update(dict(first_divergence=int(fork != "-"),
                                           outcome_change=int(event != "-"),
                                           only_gross=int(ok and not fine), only_inside=int(fine and not ok),
                                           both=int(ok and fine)))
            done = m.meet != 0 and select == mask_second
            if done:
                next_plan = plans["inside"][1]
                report["perfect"].update(dict(
                    cases=1, full_stable=int(set(plans["gross"]) == {select}),
                    inside_stops=int(next_plan == ZERO), lost_next=int(inside[0] and not inside[1]),
                    same_return=int(m.physical(select)[0] == m.physical(next_plan)[0])))
            flags = {}
            if cost == 3 and source == 0:
                before = outcome(generation(m, home), metrics[ZERO][0], 1)[0]
                flags = dict(all_clear=done, rescued=gross[0] and not before,
                             lost=before and not gross[0], full_faded=gross[0] and not all(gross))
            elif cost == 3:
                flags = dict(double=select[0] & select[1])
            elif source == 0:
                flags = dict(silent=quiet)
            for key, yes in flags.items():
                if yes and key not in notes:
                    notes[key] = journal(m, source, key, plans)
    return tables


def run():
    leaves = {}
    for n, file in ((4, "dev.json"), (6, "main.json")):
        wanted = {str(c): dict(cohort=counted_study(n, c), twins=twin_answer(n, c)) for c in (0, 3)}
        leaves[file] = compare(json.loads((ROOT/file).read_bytes()), wanted, file)
    notes = {}
    wanted = {str(c): dict(sources=independent_transfer(c, notes),
                           challenge=twin_answer(6, c, actual_prefix=True)) for c in (0, 3)}
    name = "exchange.json"
    leaves[name] = compare(json.loads((ROOT/name).read_bytes()), wanted, name)
    name = "notes.jsonl"
    actual = [json.loads(line) for line in (ROOT/name).read_bytes().splitlines()]
    leaves[name] = compare(actual, [notes[key] for key in sorted(notes)], name)
    return dict(matched=leaves, fields=sum(leaves.values()), detailed_cases=sorted(notes),
                first_stage_per_target=512, second_stage_per_target=8192, generations=8,
                work_per_long_arm=8192*2*(2+2*8)*6, pairs_with_fixed_prefix=1024)


if __name__ == "__main__":
    print(json.dumps(run(), sort_keys=True, indent=2))
