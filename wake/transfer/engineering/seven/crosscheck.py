"""Check controls and individual cycles with the independent clock queues."""

from collections import Counter, defaultdict
from math import lcm
from pathlib import Path

from clockwork import check, classify, clock, files, ordered, read, run, stream


def track(rows, route, state):
    """Observe one side only at period boundaries. Then trim the preperiod."""
    seen, steps = {}, []
    while state not in seen:
        check(len(seen) < 4, "four tail states")
        seen[state] = len(steps)
        for day in rows:
            _, times, after, _, _ = clock(route, day, 1, *state)
            steps.append((state, times))
            state = after
    head = seen[state]
    period = len(steps)-head
    while head and steps[head-1][0] == steps[head+period-1][0]:
        head -= 1
    return head, period, steps


def point(history, n):
    start, period, log = history
    if n >= start:
        n = start + (n-start) % period
    return log[n]


def bits(values):
    return sum(1 << (3-i) for i, value in enumerate(values) if value)


class Independent:
    def __init__(self, stream, route, cut):
        self.route = route
        self.cut = cut
        self.days = [day for day, u, v in stream[cut:]]
        self.stored = {}

    def compare(self, n, state):
        if (n, state) not in self.stored:
            self.stored[n, state] = self.audit(n-self.cut, state)
        return self.stored[n, state]

    def audit(self, i, state):
        a = clock(self.route, self.days[i], 1, *state)
        b = clock(self.route, self.days[i], 0, *state)
        now = [v-u for u, v in zip(a[1], b[1])]
        worse = bits(v > 0 for v in now)
        days = self.days[i+1:]+self.days[:i+1]
        left = track(days, self.route, a[2])
        if a[2] == b[2]:
            return [*now, 1, left[0], left[1], 0, 0, worse, *now, 0, 0, 0, 0]
        right = track(days, self.route, b[2])
        start, period = max(left[0], right[0]), lcm(left[1], right[1])
        before, price = now.copy(), [0]*4
        over = [0]*2
        merge, actions, changes = -1, 0, 0
        for j in range(start+period):
            (wa, u), (wb, v) = point(left, j), point(right, j)
            if wa == wb:
                if merge == -1:
                    merge = j+1
                break
            if j >= start:
                actions |= 2*(wa[0] != wb[0]) + (wa[1] != wb[1])
                for z in range(2):
                    over[z] += wb[z]-wa[z]
            dest = before if j < start else price
            for z in range(4):
                delta = v[z]-u[z]
                dest[z] += delta
                if delta > 0:
                    worse |= 8 >> z
                if j >= start and delta:
                    changes |= 8 >> z
        check(price[2:] == [2*t for t in over], "cycle wait identity")
        return [*now, merge, start, period, actions, changes, worse, *before, *price]


def component(data, prefix, length):
    for n in range(2**length):
        name = prefix+"_"+format(n, "0"+str(length)+"b")+".csv"
        yield from read(data, name)


def physical(case, i, route, answers, row, columns):
    check(list(row.values())[:len(columns)] == list(map(str, columns)), case)
    check(list(map(int, list(row.values())[len(columns):])) == answers,
          (case, i, route, answers))


def strict_old(k, direct):
    for index in range(2):
        a = [row[index] for row in k[4][:6]]
        b = [row[index] for row in direct[4][:6]]
        if sum(a) >= sum(b) or max(a) > max(b):
            return False
    return True


def audit(data, length):
    cut = 6+length*10
    fixed = component(data, "fixed", length)
    singles = component(data, "single", length)
    previous = None
    decisions = defaultdict(Counter)
    classes = defaultdict(lambda: defaultdict(Counter))
    tested = Counter()
    for (key, route), x, y in zip(ordered(length), files(data, "x"), files(data, "y"),
                                   strict=True):
        name = "_".join(map(str, key))
        check([y["case"], y["route"]] == [name, route], name)
        if previous != key[:3]:
            previous = key[:3]
            clocks = {}
        work = stream(key)
        variation = stream(key, swap=True)
        job = key[-1], route
        if job not in clocks:
            clocks[job] = Independent(work, route, cut)
        engine = clocks[job]
        model = run(work, route, "Y")
        perm = run(work, route, "P", model[2])
        check(model[0].hex() == y["Y"] and model[1].hex() == y["votes"]
              and perm[0].hex() == y["P"], (name, route, "second policy"))
        check(classify(work, route, model) == list(y.values())[5:11], "Y classifications")
        for mode in ("X", "Y"):
            alt = run(variation, route, mode)
            check(alt[0][cut:].hex() == y[mode+"v"] and
                  alt[1][cut:].hex() == y[mode+"v_votes"], "new preparation")
            idx = (x if mode == "X" else y)["first"]
            if idx:
                i = int(idx)
                state = (run(work, route, "X") if mode == "X" else model)[3][i]
                ans = engine.compare(i, state)
                physical(name, i, route, ans, next(singles), (name, route, mode, i))
                tested["first_single"] += 1
        a = run(work, route, "X", shadow=True)
        b = run(work, route, "Y", shadow=True)
        check(a[0] == b[0] and a[0].hex() == x["K"] and a[1][cut:].hex() == y["XK"]
              and b[1][cut:].hex() == y["YK"], "shared history")
        old = strict_old(a, run(work, route, "I"))
        check(int(y["old"]) == old, "old benefit")
        history = []
        last = None
        for n, (day, uv, short) in enumerate(work):
            ready = 16*n+day[0]
            signals = (uv, ready-last if n else None)
            last = ready
            if n >= cut and not short:
                values = engine.compare(n, a[3][n])
                if key[3] == 0:
                    physical(name, n, route, values, next(fixed), (*key[:3], key[-1], route, n))
                    tested["common_physics"] += 1
                tested["common_jobs"] += 1
                take, guarded = bool(a[1][n] % 2), bool(b[1][n] % 2)
                valid = values[0] < 0 and values[1] <= 0
                risk = max(values[-2:]) > 0
                for group in (("all", "old") if old else ("all",)):
                    row = decisions[route, group]
                    row["seen"] += 1
                    row["allow_x"] += take
                    row["allow_y"] += guarded
                    row["extra_risk"] += guarded and not take and risk
                    if take and valid:
                        row["risk" if risk else "safe"] += 1
                        row["hidden"] += risk and values[9] < 4
                        if not guarded:
                            row["reject_risk" if risk else "reject_safe"] += 1
                        visible = tuple(history)+(signals,)
                        classes[route, "full" if group == "all" else "old"][visible][risk] += 1
            code = a[0][n]
            history.append((signals, int(code >= 64), bool(code & 32), bool(code & 16)))
    check(next(fixed, None) is None and next(singles, None) is None, "trailing events")
    for row in read(data, "filter.csv"):
        sample = decisions[row["route"], row["scope"]]
        check(all(sample[k] == int(row[k]) for k in
                  "seen allow_x allow_y risk safe reject_risk reject_safe hidden extra_risk".split()),
              "filter count")
    for row in read(data, "ambiguity.csv"):
        if row["sample"] == "vary_D_only":
            continue
        sets = classes[row["route"], row["sample"]]
        mixed = sum(len(c) == 2 for c in sets.values())
        minimum = sum(min(c[False], c[True]) for c in sets.values())
        check([len(sets), mixed, minimum] ==
              [int(row[k]) for k in ("groups", "mixed", "minimum")], "local classes")
    return dict(tested)


if __name__ == "__main__":
    fileset = {p.name[4:]: p.read_bytes() for p in Path(".").glob("dev_*")}
    print(audit(fileset, 3))
