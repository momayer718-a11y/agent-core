"""Replay the registered calendars. Only this scorer can compare both physical choices."""

from collections import Counter
from functools import lru_cache
from itertools import product
import json
import sys

from conveyor import (CLOCKS, PORTS, WORDS, check, closing, dial, elapsed, grade, habit,
                      improving, packet, rings, window)
from transfer import METHODS, receive_all

FIELDS = ("jobs", "total", "saved", "worst_sum", "worst_change", "late", "late_change",
          "faster", "slower")
EDITS = ("mask", "swap", "reverse")
HEADER = ("cycle", "offset", "ports", "unit", "benefit", "maps", *METHODS)
measure = lru_cache(maxsize=8192)(grade)


def stamp(i):
    return "-" if i is None else str(i+1)


def earliest(flags):
    return stamp(next((i for i, flag in enumerate(flags) if flag), None))


def bits(flags):
    return sum(int(bit) << i for i, bit in enumerate(flags))


def flatten(keys):
    return "".join(map(str, keys))


def spans(path):
    intervals = []
    start = None
    for i, fire in enumerate((*path, False)):
        if fire and start is None:
            start = i
        if not fire and start is not None:
            intervals.append((start, i))
            start = None
    singles = {a for a, b in intervals if b-a == 1 and a > 0 and b < len(path)}
    reopen = [i for i in range(len(path)-6)
              if path[i] and path[i+6] and not all(path[i:i+7])]
    return dict(runs=len(intervals), multiple=sum(b-a > 1 for a, b in intervals),
                single=len(singles), left=int(path[0]), right=int(path[-1]),
                returned=sum(b < len(path) for _, b in intervals),
                again=len(reopen), again_sites=int(bool(reopen)),
                single_again=sum(i in singles and i+6 in singles for i in reopen))


def money():
    return dict(sides=[Counter() for _ in range(3)], peak=[Counter() for _ in range(3)],
                rating=Counter())


def accumulate(book, scores, weight=1):
    book["rating"][improving(scores)] += weight
    for k, values in enumerate(scores):
        for key, v in zip(FIELDS, values, strict=True):
            book["sides"][k][key] += weight*v
        book["peak"][k][str(values[3])] += weight


def arm():
    return dict(events=Counter(), statuses=Counter(), starts=Counter(), known=Counter(),
                spans=Counter(), instant=[0]*13, harms=[0]*13, budget=Counter())


def summarize(record):
    values = record.pop("budget")
    for key in ("work", "whole", "including_source"):
        record[key] = money()
    for triplet, multiplicity in values.items():
        for name, block in zip(("work", "whole", "including_source"), triplet, strict=True):
            accumulate(record[name], block, multiplicity)


def decisions(steps, unit, habit_ticks):
    check(all(step.hold in (0, habit_ticks) and step.hold % unit == 0 for step in steps), "hold")
    return tuple(step.hold == 0 for step in steps)


def record_trial(book, path, outcomes, available, steps, costs):
    hits = tuple(a and b for a, b in zip(path, available, strict=True))
    harms = tuple(a and not b for a, b in zip(path, available, strict=True))
    book["events"].update(dict(sites=1, jobs=len(path), gain=sum(hits), harm=sum(harms),
                               skipped=sum(available)-sum(hits), possible=sum(available),
                               no_opportunity=int(not any(available)),
                               idle=int(not any(path)), hurt_sites=int(any(harms)),
                               exact=int(path == available)))
    book["statuses"].update(s.status for s in steps)
    book["starts"][earliest(path)] += 1
    book["known"][earliest(s.status in ("slow", "fast") for s in steps)] += 1
    book["spans"].update(spans(path))
    for i in range(len(path)):
        book["instant"][i] += int(path[i])
        book["harms"][i] += int(harms[i])
    check((sum(hits), sum(harms)) == costs[0][0][-2:], "decision and score")
    check(all(j.done-j.start == 1 for row in outcomes for j in row), "work lost")
    book["budget"][costs] += 1


def record_alignment(book, steps, path, ports):
    true_map = tuple(ports.index(k) for k in range(3))
    check(all(true_map in s.live for s in steps), "lost correspondence")
    unique = [len(s.live) == 1 for s in steps]
    book["first_unique"][earliest(unique)] += 1
    early_actions = [a and not b for a, b in zip(path, unique)]
    book["counts"].update(dict(nonunique_end=int(not unique[-1]), prior=sum(early_actions),
                               prior_sites=int(any(early_actions)),
                               acted_without_unique=int(not unique[-1] and any(path))))
    for i, step in enumerate(steps):
        book["remaining"][i][str(len(step.live))] += 1


def record_change(entry, x, y, changed):
    a, b, cost1 = x
    c, d, cost2 = y
    diff = [p != q for p, q in zip(a, c)]
    entry["counts"].update(dict(sites=1, input=int(changed), action_sites=int(any(diff)),
                                action=sum(diff), reason=sum(i.status != j.status for i, j in zip(b, d)),
                                missed_now=sum(p and not q for p, q in zip(a, c)),
                                added_now=sum(q and not p for p, q in zip(a, c)),
                                **{k: r[2]-l[2] for k, l, r in zip(("A", "B", "C"), cost1, cost2)}))
    entry["first"][earliest(diff)] += 1


def history(ring, clock):
    donor = tuple(window(q, ages, 0) for q, ages in enumerate(ring+ring[:1]))
    could_wait = tuple(window(q, ages, 1) for q, ages in enumerate(ring+ring[:1]))
    warm, pause = habit(clock)
    raw = tuple(window(q+7, (2,)*3 if q == 0 else (1,)*3, 0) for q in range(6))
    check(improving(measure(raw, warm)) == "gain" and pause == clock[1], "habit not useful")
    return donor, could_wait, warm, raw, pause


def run(split):
    catalog = rings(split)
    expected = (864 if split == "dev" else 7776)
    check(len(catalog)*72 == expected, "calendar size")
    arms = {k: arm() for k in METHODS}
    changes = {k: dict(counts=Counter(), first=Counter()) for k in EDITS}
    align = dict(first_unique=Counter(), remaining=[Counter() for _ in range(13)], counts=Counter())
    clocks = Counter()
    origin, old = money(), money()
    journal = [",".join(HEADER)]
    for ring in catalog:
        code = flatten(WORDS.index(p) for p in ring)
        memory = packet(ring)
        for offset in range(6):
            tasks = closing(ring, offset)
            held = tuple(window(13+i, p, 1) for i, p in enumerate(tasks))
            free = tuple(window(13+i, p, 0) for i, p in enumerate(tasks))
            truth = tuple(improving(measure((a,), (b,))) for a, b in zip(held, free))
            check(set(truth) <= {"gain", "harm"}, "flat action")
            possible = tuple(t == "gain" for t in truth)
            for ports in PORTS:
                previous = {}
                for clock in CLOCKS:
                    unit = clock[1]
                    donor, could, warm, raw, pause = history(ring, clock)
                    accumulate(origin, measure(could, donor))
                    accumulate(old, measure(raw, warm))
                    frames = tuple(dial(13+i, p, ports, clock) for i, p in enumerate(tasks))
                    actual = donor+warm
                    results = {}
                    for method in METHODS:
                        steps = receive_all(memory, pause, method, frames)
                        path = decisions(steps, unit, pause)
                        outcome = tuple(free[i] if p else held[i] for i, p in enumerate(path))
                        costs = (measure(held, outcome), measure(actual+held, actual+outcome),
                                 measure(could+warm+held, actual+outcome))
                        record_trial(arms[method], path, outcome, possible, steps, costs)
                        results[method] = (path, steps, costs[0])
                        if previous:
                            clocks[method] += int(path != previous[method][0])
                    previous = results
                    baseline, steps, _ = results["rank"]
                    record_alignment(align, steps, baseline, ports)
                    for edit in EDITS:
                        differs = edit != "swap" or memory[1][-1] != memory[2][-1]
                        record_change(changes[edit], results["rank"], results[edit], differs)
                    journal.append(",".join(map(str, (code, offset, flatten(ports), unit, bits(possible),
                                                    flatten(len(x.live) for x in steps),
                                                    *(bits(results[k][0]) for k in METHODS)))))
    check(len(journal)-1 == expected, "missing sites")
    for record in arms.values():
        summarize(record)
        check(record["events"]["jobs"] == expected*13, "choices")
        for book, size in (("work", 13), ("whole", 26), ("including_source", 26)):
            check(all(side["jobs"] == expected*size for side in record[book]["sides"]), "jobs")
    return (dict(split=split, cycles=len(catalog), sites=expected, acquisition=origin, warm=old,
                 alignment=align, changed_clock=clocks, changes=changes, methods=arms),
            "\n".join(journal)+"\n")


def encode(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"))+"\n"


if __name__ == "__main__":
    report, rows = run(sys.argv[1])
    sys.stdout.write(encode(report))
    sys.stderr.write(rows)
