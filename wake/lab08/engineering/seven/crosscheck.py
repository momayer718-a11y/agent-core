"""Second implementation of the physical sequence, prices and grouping."""

from collections import Counter, defaultdict
import csv
from io import StringIO
import re


def check(ok, info):
    if not ok:
        raise ArithmeticError(info)


def table(data, tag, key):
    return csv.DictReader(StringIO(data[tag + "_" + key + ".csv"]))


def same(row, facts, label):
    for k, value in facts.items():
        check(row.get(k) == str(value), (label, k, value, row.get(k)))


def save(header, tuples):
    f = StringIO(newline="")
    out = csv.writer(f, lineterminator="\n")
    out.writerow(header.split())
    out.writerows(tuples)
    return f.getvalue()


def decode(data, tag):
    def batch(name, serial, column, parse):
        result = []
        for j, r in enumerate(table(data, tag, name)):
            check(j == int(r[serial]), "index")
            result.append(tuple(parse(x) for x in r[column].split("/")))
        check(len(result) == len(set(result)), "duplicate key")
        return result
    sites = batch("journeys", "plan", "starts_ready_meters",
                  lambda x: tuple(map(int, x.split("."))))
    paths = batch("traces", "tape", "wait_press_collection", lambda x: tuple(map(int, x)))
    return sites, paths


def advance(a, w):
    """Compute starts against two independent machine availability clocks."""
    send = (a[2], a[3] + w)
    free = min(send) + (1 if len(set(send)) == 1 else 0)
    finished = []
    rows = [None, None]
    expected = [w, 0, 0, 0, 0]
    for side in sorted(range(2), key=send.__getitem__):
        job = send[side]
        machine = max(job, free)
        free = machine + 2
        expected[side + 1] = machine - job
        finished.append((free, side, machine))
    free = 0
    for done, s, began in sorted(finished):
        pickup = max(free, done)
        free = pickup + 3
        rows[s] = (a[s], a[s + 2], send[s], began, done, pickup, free)
        expected[3 + s] = pickup - done
    return tuple(expected), tuple(rows)


def options(items):
    pairs = []
    target = []
    last = 0
    for a in items:
        check(last <= min(a[:2]), "overlapping batches")
        pair = [advance(a, w) for w in (0, 1)]
        now, keep = [r[1] for r in pair]
        last = max(row[6] for logs in (now, keep) for row in logs)
        earlier = (now[1][4] < keep[1][4] and now[0][4] <= keep[0][4]
                   and all(now[s][6] <= keep[s][6] for s in (0, 1)))
        target.append(0 if earlier else 1)
        pairs.append(pair)
    return pairs, target


def cost(side, logs, old, best):
    a, b, c = [[pair[side] for pair in group] for group in (logs, old, best)]
    dt = [r[4] - r[1] for r in a]
    saved = [y[4] - x[4] for x, y in zip(a, b, strict=True)]
    outs = [y[6] - x[6] for x, y in zip(a, b, strict=True)]
    margin = [x[4] - z[4] for x, z in zip(a, c, strict=True)]
    slow = any(x[5] - x[4] > y[5] - y[4] for x, y in zip(a, b, strict=True))
    bill = dict(ready=sum(dt), travel=sum(r[4] - r[0] for r in a),
                exit=sum(r[6] - r[0] for r in a), worst=max(dt), late=sum(d > 4 for d in dt),
                queue=sum(r[3] - r[2] for r in a), pickup=sum(r[5] - r[4] for r in a),
                save=sum(saved), out_save=sum(outs), prep_save=sum(saved[12:-5]),
                prep_room=sum(margin[12:-5]), end_save=sum(saved[-5:]))
    return bill, min(saved) < 0, min(outs) < 0, slow, sum(u > 0 for u in outs[-5:])


def score(word, target, costs):
    parts = list(re.finditer("0+", word))
    singles = sum(m.end() - m.start() == 1 and m.start() > 0 and m.end() < 5 for m in parts)
    pairs = Counter(zip(word, target, strict=True))
    same_word = word == target
    harm, late, extra = (any(row[k] for row in costs) for k in (1, 2, 3))
    wins = costs[1][4]
    success = target == "10101" and same_word and singles == 2 and not harm and not late
    return dict(runs=len(parts), singles=singles,
                multi=sum(len(m.group()) > 1 for m in parts),
                edge=sum(m.start() == 0 or m.end() == 5 for m in parts),
                catch=pairs["0", "0"], misuse=pairs["0", "1"], miss=pairs["1", "0"],
                fit=int(same_word), first_y=int(word[1] == target[1]), harm=int(harm),
                later=int(late), more_queue=int(extra), exit_wins=wins, strict=int(success),
                stable_queue=int(success and not extra), two_exits=int(success and wins == 2))


def audit(data, tag, schedule, rules, validate):
    plans, tapes = decode(data, tag)
    sites, runs, bills, edits = (iter(table(data, tag, k)) for k in ("cases", "runs", "bills", "edits"))
    plans_used, tapes_used = set(), set()
    totals = defaultdict(Counter)
    n = jobs = ordinary = exceptions = 0
    for i, (meta, items) in enumerate(schedule):
        site = next(sites)
        plan = int(site["plan"])
        plans_used.add(plan)
        check(plans[plan] == items, ("itinerary", i))
        variants, wanted = options(items)
        target = "".join(map(str, wanted[-5:]))
        same(site, dict(id=i, target=target, usefulP=8, usefulF=8, **meta), "calendar")
        paths = {}
        raw = {}
        for method in rules:
            r = raw[method] = next(runs)
            serial = int(r["tape"])
            tapes_used.add(serial)
            logs = paths[method] = []
            for v, recorded in zip(variants, tapes[serial], strict=True):
                wait = recorded[0]
                check(wait in (0, 1), "wait")
                expected, pair = v[wait]
                check(recorded == expected, ("queue", i, method))
                logs.append(pair)
            n += 1
            jobs += 2 * len(logs)
        ref, best = paths["keep"], paths["oracle"]
        for s in (0, 1):
            diff = [r[s][4] - old[s][4] for r, old in zip(paths["now"][4:12], ref[4:12])]
            check(sum(diff) == 8 and min(diff) >= 0, "habit benefit")
            check(all(r[s][6] >= old[s][6] for r, old in zip(paths["now"][4:12], ref[4:12])),
                  "initial delivery")
        for name, logs in paths.items():
            word = "".join(str(pair[1][2] - pair[1][1]) for pair in logs[-5:])
            costs = [cost(s, logs, ref, best) for s in (0, 1)]
            stats = score(word, target, costs)
            same(raw[name], dict(id=i, rule=name, word=word, **stats), "outcome")
            paid = dict(id=i, rule=name)
            for s, (bill, *_) in enumerate(costs):
                role = "p" if s == 0 else "f"
                letter = "A" if meta["first"] == s else "B"
                paid.update({k + letter: v for k, v in bill.items()})
                for k, new in zip(("save", "out_save", "prep_save", "prep_room", "end_save"),
                                  ("save", "out", "prep", "room", "tail")):
                    stats[new + "_" + role] = bill[k]
            same(next(bills), paid, "bill")
            groups = dict(all="*", target=target, history=f"{meta['prefix']}.{target}",
                          pace=f"{meta['tempo']}.{target}")
            groups.update({k: str(meta[k]) for k in ("prefix", "tempo", "wire", "first")})
            for k, v in groups.items():
                totals[name, k, v].update(dict(n=1, **stats))
            actual = tuple((a[4:], f[2] - f[1], f[4] - f[2])
                           for a, (_, f) in zip(items, logs, strict=True))
            validate(i, meta, name, actual, wanted, edits)
            if name != "oracle":
                ordinary += len(actual)
                exceptions += sum(w == 0 for _, w, _ in actual[12:])
    check(all(next(r, None) is None for r in (sites, runs, bills, edits)), "extra data")
    check(plans_used == set(range(len(plans))) and tapes_used == set(range(len(tapes))), "unused")
    for rec in table(data, tag, "summary"):
        k = rec["rule"], rec["factor"], rec["level"]
        same(rec, totals.pop(k), ("summary", k))
    check(not totals, "missing totals")
    return save("batch schedules runs services local_actions immediate_after_initial",
                [(tag, n // len(rules), n, jobs, ordinary, exceptions)])
