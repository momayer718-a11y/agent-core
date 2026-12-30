"""Independent reconstruction from case indices. No experimental code imports."""

from collections import Counter, defaultdict
import json
from pathlib import Path
from typing import NamedTuple

HERE = Path(__file__).resolve().parent
INITIAL = ("single", "recent", "busy")
MORE = INITIAL + ("concur", "infer")
CYCLE = ("local", "repeat", "open")


class Grid(NamedTuple):
    name: str
    engine: str
    mode: str
    n: int
    length: int
    methods: tuple
    main: str


def grids():
    for engine in ("queue", "heat"):
        yield Grid(engine, engine, "first", 12960, 9, INITIAL, "single")
        yield Grid("second_" + engine, engine, "second", 12960, 9, MORE, "infer")
        for mode in ("clear", "late", "gaps", "names", "noise", "copy"):
            yield Grid(engine[0] + mode, engine, mode, 1096 if mode == "copy" else 2740, 11, MORE, "infer")
        for mode in ("base", "extra", "short"):
            yield Grid(engine[0] + mode, engine, mode, 1296 if mode == "base" else 2592, 36, CYCLE, "repeat")


def check(ok, why):
    if not ok:
        raise AssertionError(why)


def digits(n, size, symbols):
    row = []
    for _ in range(size):
        n, slot = divmod(n, len(symbols))
        row.append(symbols[slot])
    check(n == 0, "calendar index")
    return row[::-1]


def calendar(grid, j):
    mode, size = grid.mode, grid.length
    independent = None
    if size == 9:
        number, gate = divmod(j, 5)
        index, start = divmod(number, 2)
        pattern = digits(index, 4, [(0, 0), (1, 0), (0, 1), (3, 0), (0, 3), (2, 2)])
        jobs = [start ^ (i & 1) for i in range(size)]
        loads = (pattern * 3)[:size]
    elif size == 11:
        number, gate = divmod(j, 2 if mode == "copy" else 5)
        index, start = divmod(number, 2)
        if index < 243:
            pattern = digits(index, 5, [(0, 0), (4, 0), (0, 4)])
        else:
            pattern = digits(index - 242, 5, [(0, 0), (2, 2)])
        jobs = [int(bit) ^ start for bit in "11010011010"]
        loads = (pattern * 3)[:size]
        if mode == "copy":
            independent, gate = (gate, loads), 4
    else:
        number, outside = divmod(j, 2)
        number, gate = divmod(number, 4)
        number, h = divmod(number, 1 if mode == "base" else 2)
        index, start = divmod(number, 2)
        pattern = digits(index, 4, [(0, 0), (2, 0), (0, 2)]) + [(0, 0)] * 8
        jobs = ([1, start, 0, 1] + [int(mode == "short")] * 8) * 3
        loads = [list(pair) for pair in pattern * 3]
        if mode != "base":
            for slot, who, amount in ((12, h, 1), (13, 1 - h, 1), (24, h, 3), (26, 1 - h, 3)):
                loads[slot][who] += amount
        if outside:
            independent, gate = (gate, pattern * 3), 4
    measured = loads
    if mode == "noise":
        measured = [(a + 1 - i % 2, b + i % 2) for i, (a, b) in enumerate(loads)]
    return jobs, loads, measured, gate, independent


def residuals(engine, jobs, loads):
    # Queue = cumulative excess minus its lowest preceding level.
    # Heat = a binary-weighted prefix divided once, with integer truncation.
    out = []
    for side in (0, 1):
        values = []
        prefix = floor = 0
        for i, q in enumerate(jobs):
            if engine == "queue":
                values.append(prefix - floor)
                prefix += loads[i][side] - 2 * (1 - q)
                floor = min(prefix, floor)
            else:
                values.append(prefix >> i)
                prefix += (loads[i][side] + q) << i
        out.append(values)
    return list(zip(*out))


def durations(z, q):
    low, high = sorted(z)
    idle = 2 * (1 + q)
    return [x + idle for x in (*z, low, high, 0)]


def effects(lags):
    # Enumerate the truth table for toggling the on-time indicators.
    a, b = lags[0] <= 5, lags[1] <= 5
    def times(x, y):
        return (x, y, x or y, x and y, True)
    original = times(a, b)
    change0 = times(not a, b)
    change1 = times(a, not b)
    return [4 * (not ok) + int(ok != change0[j]) + 2 * (ok != change1[j])
            for j, ok in enumerate(original)]


def reconstruct(grid, j):
    jobs, actual, measured, g, copy = calendar(grid, j)
    physical = residuals(grid.engine, jobs, actual)
    expected = residuals(grid.engine, jobs, measured)
    separate = residuals(grid.engine, jobs, copy[1]) if copy else None
    rows = []
    for i, q in enumerate(jobs):
        times = durations(physical[i], q)
        lag = durations(separate[i], q)[copy[0]] if copy else times[g]
        seen = 4 * i + lag
        if grid.mode == "late":
            seen += 5
        if grid.mode == "gaps" and i % 3 != 0:
            seen = -1
        mask = effects(times)[g] % 4
        rows.append([q, *measured[i], *times[:2], lag, seen, mask, int(g < 4)])
    return g, rows, expected


def earliest(items):
    return min(items, default=None)


def locate(rows, g):
    failed, singles, changes, differences = [], [], [], []
    both = []
    for i, row in enumerate(rows, 1):
        a, b, t, seen = row[3:7]
        n = (a < 6) + (b < 6)
        if t > 5:
            failed.append(i)
        if g == 2 and n == 1:
            singles.append(i)
            if i - 1 in both:
                changes.append(i)
        if n == 2:
            both.append(i)
        if a != b:
            x, y = sorted((a + 4 * (i - 1), b + 4 * (i - 1)))
            differences.append((i, x, y, seen))
    back = earliest(k for k in both if changes and k > changes[0])
    available = earliest(k for k in range(1, len(rows) + 1)
                         if any(0 <= seen < (k - 1) * 4 and y < (k - 1) * 4 for _, _, y, seen in differences))
    return [earliest(failed), earliest(changes), earliest(singles), back,
            *(earliest(z[c] for z in differences) for c in range(3)), available]


def same_value(collection):
    distinct = set(collection)
    if len(distinct) != 1:
        return -1
    return distinct.pop()


def vote(pair, options):
    a, b = pair
    return -1 if a == b else options[int(a < b)]


def from_prefix(grid, rows, expected):
    """Rebuild each decision from the prior rows alone, ignoring receipt codes."""
    is_shift = grid.methods == CYCLE
    predicted = [durations(expected[i], r[0]) for i, r in enumerate(rows)]
    agreement = [set(k for k, val in enumerate(p) if val == row[5])
                 for p, row in zip(predicted, rows)]
    completed = [{k for k, val in enumerate([r[3], r[4], min(r[3:5]), max(r[3:5]), 2 + 2 * r[0]])
                  if val == r[5]} for r in rows]
    for i in range(len(rows)):
        full = set(range(4 if is_shift else 5))
        modeled = set(range(5))
        calendar = defaultdict(set)
        recent = [-1, -1]
        volume = [0, 0]
        for j, r in enumerate(rows[:i]):
            for side in (0, 1):
                if r[1 + side]:
                    recent[side] = max(recent[side], 4 * j + 1)
                    volume[side] += r[1 + side]
                end = 4 * j + r[3 + side]
                if end < 4 * i:
                    recent[side] = max(recent[side], end)
                    volume[side] += 1
            if 0 <= r[6] < 4 * i:
                if 4 * j + max(r[3:5]) < 4 * i:
                    full.intersection_update(completed[j])
                modeled.intersection_update(agreement[j])
                calendar[j % 12, r[0]].add(r[5])

        cycle_ok = is_shift and all(len(x) == 1 for x in calendar.values())
        mask = sum(2 ** k for k in full) + 16 * cycle_ok
        answer = [mask, *expected[i], *recent, *volume]
        alternatives = []
        for q in (0, 1):
            codes = effects(durations(expected[i], q))
            feasible = {codes[k] for k in full}
            if is_shift:
                more = set(feasible)
                if cycle_ok:
                    learned = calendar.get((i % 12, q))
                    more.update([4 * (s > 5) for s in learned] if learned else [0, 4])
                result = [same_value(feasible), same_value(more), -1]
            else:
                result = [codes[min(full)] if len(full) == 1 else -1, vote(recent, codes), vote(volume, codes)]
                if grid.methods == MORE:
                    result.extend((same_value(feasible), same_value(codes[k] for k in modeled)))
            alternatives.append(result)
        for a, b in zip(*alternatives, strict=True):
            answer.extend([a, b])
        yield answer


def decision_times(rows, answers, methods, clock):
    data = []
    for j in range(len(methods)):
        k = 7 + 2 * j
        given = [a[k + x[0]] for a, x in zip(answers, rows)]
        start = earliest(i for i, g in enumerate(given, 1) if g >= 0)
        wrong = earliest(i for i, (g, x) in enumerate(zip(given, rows), 1) if g >= 0 and g % 4 != x[7])
        line = [start, wrong]
        for where in clock[:2]:
            if where is None:
                line.append(None)
                continue
            target = rows[where - 1]
            last_miss = max((i for i, a in enumerate(answers[:where], 1)
                             if a[k + target[0]] not in (target[7], target[7] + 4)), default=0)
            line.append(where - last_miss - 1 if last_miss < where else None)
        data.append(line)
    return data


def empty_point():
    return dict(exact=0, wrong=0, unanswered=0, exact_with_timing=0, extra=0, missing=0,
                held=0, opportunity_numerator=0, lead={}, matrix=[[0] * 5 for _ in range(4)])


def rescore(totals, primary, rows, answers, grid, clock, times):
    index = grid.methods.index(grid.main)
    offset = 7 + 2 * index
    guesses = [a[offset + r[0]] for a, r in zip(answers, rows)]
    totals["runs"] += 1
    totals["requests"] += len(rows)
    totals["T"] += clock[0] is not None
    totals["F"] += clock[1] is not None
    totals["regained"] += clock[3] is not None
    primary["ever_answer"] += times[index][0] is not None
    primary["ever_wrong"] += times[index][1] is not None
    for forecast, r in zip(guesses, rows, strict=True):
        late = r[5] > 5
        totals["late" if late else "timely"] += 1
        totals["no_individual_but_joint"] += r[7] == 0 and r[8] == 1
        totals["both_individual"] += r[7] == 3
        column = (("retained", "false_stops"), ("residual", "saved"))[late][forecast >= 4]
        primary[column] += 1
        primary["answer" if forecast >= 0 else "unanswered"] += 1
        if forecast >= 0:
            choice = forecast & 3
            primary["exact" if choice == r[7] else "wrong"] += 1
            primary["extra"] += bool(choice & ~r[7])
            primary["missing"] += bool(r[7] & ~choice)
    for j, name in enumerate(("T", "F")):
        if clock[j] is None:
            continue
        i = clock[j] - 1
        p = primary[name]
        guess, truth = guesses[i], rows[i][7]
        p["matrix"][truth][guess % 4 if guess >= 0 else 4] += 1
        p["held"] += guess >= 4
        quota = sum(g > 3 for g in guesses)
        p["opportunity_numerator"] += sum((i - s) % len(rows) < quota for s in range(len(rows)))
        if guess < 0:
            p["unanswered"] += 1
        else:
            chosen = guess & 3
            check(sum((chosen + shift) % 4 == truth for shift in range(4)) == 1, "rotations")
            p["exact_with_timing"] += guess == truth + 4 * (rows[i][5] > 5)
            p["exact" if truth == chosen else "wrong"] += 1
            p["extra"] += bool(chosen & ~truth)
            p["missing"] += bool(truth & ~chosen)
            if chosen == truth:
                gap = str(times[index][j + 2])
                p["lead"][gap] = p["lead"].get(gap, 0) + 1


def ceiling(tables, j, rows, z, answers, clock):
    """Matched histories among the same five possible gates at fixed workload."""
    times = [durations(zz, r[0]) for zz, r in zip(z, rows)]
    for event, pos in zip(("T", "F"), clock[:2]):
        if pos is None:
            continue
        i = pos - 1
        counter = tables[event]
        counter["runs"] += 1
        revealed = set(range(5))
        exact_clock = set(range(5))
        for k in range(i):
            seen = rows[k][6] < 4 * i
            for g, duration in enumerate(times[k]):
                if seen and rows[k][5] != duration:
                    revealed.discard(g)
                    exact_clock.discard(g)
                if not seen and 4 * k + duration < 4 * i:
                    exact_clock.discard(g)
        check(j % 5 in exact_clock and exact_clock <= revealed, "twin missing")
        targets = effects(times[i])
        for label, ids in (("positive", revealed), ("clock", exact_clock)):
            counter[label + "_influence"] += len({targets[g] % 4 for g in ids}) == 1
            counter[label + "_joint_answer"] += len({targets[g] for g in ids}) == 1
        issued = answers[i][15 + rows[i][0]]
        check(issued == same_value(targets[g] for g in revealed), "incomplete agreement")
        counter["issued"] += issued >= 0
        if len({targets[g] % 4 for g in exact_clock}) > 1:
            counter["opposite_with_same_history"] += 1


def transitions(data, j, rows, answers, clock):
    t, f, _, back = clock[:4]
    if not f:
        return
    i, k = f - 1, back - 1
    q = rows[i][0]
    c = data["counts"]
    c["F"] += 1
    c["same_type_adjacent_recovery"] += rows[i - 1][0] == q == rows[k][0]
    if answers[i][9 + q] != rows[i][7]:
        return
    c["point_hit"] += 1
    c["point_hit_before_T"] += t is not None and f < t
    if answers[i][0] != 4:
        return
    c["gate_known_at_F"] += 1
    if answers[i - 1][0] != 4 or answers[i - 1][9 + rows[i - 1][0]] != 0:
        return
    c["also_known_at_previous"] += 1
    c["known_with_T_later"] += t is not None and f < t
    prior, recovery = answers[i - 1][9 + q] == 0, answers[k][9 + q] == 0
    c["same_query_predicted_before_and_at_recovery"] += prior and recovery
    if rows[i - 1][0] != q or not prior:
        return
    indices = [b for b in range(k, len(rows)) if rows[b][0] == q and answers[b][0] == 4
               and answers[b][9 + q] == 0 and rows[b][7:9] == [0, 1]]
    if indices:
        data["actual_return"].append([j, f - 1, f, back, indices[0] + 1, t])


def read_summary(name):
    return json.loads((HERE / (name + ".json")).read_bytes())


def batches(grid):
    for part in sorted(HERE.glob(grid.name + "_[0-9][0-9].jsonl")):
        with part.open("rb") as f:
            for line in f:
                yield json.loads(line)


def one(grid):
    summary = read_summary(grid.name)
    counts = Counter()
    score = Counter({field: 0 for field in ("answer", "exact", "wrong", "unanswered", "extra", "missing",
                                            "saved", "residual", "false_stops", "retained",
                                            "ever_answer", "ever_wrong")})
    score["T"], score["F"] = empty_point(), empty_point()
    extra = {}
    if grid.mode == "clear":
        extra["limits"] = {"T": Counter(), "F": Counter()}
    if grid.mode == "extra":
        extra["transition"] = dict(counts=Counter(), actual_return=[])
    j = 0
    for batch in batches(grid):
        labels = ["Z.7", "08"] if grid.mode == "names" else ["east", "west"]
        check(batch["calibration"] == [grid.engine, labels, [[0, 2, 2, 2], [1, 4, 4, 4]]], "calibration")
        check(batch["old"] == [1, 1] and batch["start"] == j, "order")
        check(batch["methods"] == list(grid.methods), "columns")
        for gate, clock, stored_times, body in batch["tracks"]:
            g, rows, z = reconstruct(grid, j)
            check(gate == g and rows == [r[:9] for r in body], ("physical events", grid.name, j))
            check(locate(rows, g) == clock, ("transition", grid.name, j))
            answers = list(from_prefix(grid, rows, z))
            check(answers == [batch["codes"][r[9]] for r in body], ("prefix", grid.name, j))
            stamps = decision_times(rows, answers, grid.methods, clock)
            check(stamps == stored_times, ("decision times", grid.name, j))
            rescore(counts, score, rows, answers, grid, clock, stamps)
            if grid.mode == "clear":
                ceiling(extra["limits"], j, rows, z, answers, clock)
            if grid.mode == "extra":
                transitions(extra["transition"], j, rows, answers, clock)
            j += 1
    check(j == grid.n and counts["requests"] == grid.n * grid.length, "denominator")
    archived = summary["groups"]["all"]
    for key, v in counts.items():
        check(v == archived[key], (grid.name, key, v))
    main = archived["methods"][grid.main]
    check(set(main) == set(score), "incomplete metric set")
    for key, v in score.items():
        check(v == main[key], (grid.name, key, v, main[key]))
    return dict(counts=counts, method=grid.main, exact_T=score["T"]["exact"], exact_F=score["F"]["exact"],
                wrong=score["wrong"], postponed_correct=score["false_stops"], **extra)


def measure():
    data = {g.name: one(g) for g in grids()}
    return dict(runs=sum(x["counts"]["runs"] for x in data.values()),
                requests=sum(x["counts"]["requests"] for x in data.values()), studies=data)


if __name__ == "__main__":
    print(json.dumps(measure(), indent=2, sort_keys=True))
