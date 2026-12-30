"""Post-run measurements, kept out of the physical and decision code."""

from collections import Counter
import csv
import io

from press import visible


def table(rows):
    stream = io.StringIO()
    out = csv.DictWriter(stream, list(rows[0]), lineterminator="\n")
    out.writeheader()
    out.writerows(rows)
    return stream.getvalue().encode("ascii")


def digits(values):
    return "x" + "".join(map(str, values))


def elapsed(row):
    return row[3] - row[0]


def costs(seq):
    items = tuple(map(elapsed, seq))
    return sum(items), max(items), sum(t > 2 for t in items)


def faster(current, reference, strict=True):
    a, b = costs(current), costs(reference)
    return (not strict or a[0] < b[0]) and all(x <= y for x, y in zip(a, b))


def row(pair, shifted, run, keep):
    result = {"pair": pair.key, "away": int(shifted), "hit": digits(run.hits)}
    for name in "ab":
        seq, old = getattr(run, name), getattr(keep, name)
        total, worst, late = costs(seq)
        delta = [elapsed(x)-elapsed(y) for x, y in zip(seq, old)]
        observed = dict(wait=digits(t[1] for t in seq), work=digits(t[3]-t[2] for t in seq),
                        delta="".join("s" if v > 0 else "f" if v < 0 else "." for v in delta),
                        intent=sum(t[1] for t in seq), prep=sum(t[2]-t[0]-t[1] for t in seq),
                        active=sum(t[3]-t[2] for t in seq), notice=sum(t[4]-t[3] for t in seq),
                        total=total, worst=worst, late=late, end=max(t[3] for t in seq),
                        known=max(t[4] for t in seq))
        result.update({field + "_" + name: value for field, value in observed.items()})
    return result


def first_index(seq):
    return next((i for i, flag in enumerate(seq) if flag), "")


def fork(a, b):
    return first_index(x[1] != y[1] for x, y in zip(a, b))


def first_receipt(seq, j):
    return first_index(t[0] >= seq[j][4] for t in seq)


def assess(pair, boards):
    """Use both worlds of a pair. No labels or score are supplied to the machines."""
    e = pair.event
    start = e+2
    first, second = (d["usual"] for d in boards)
    prefix = slice(4, 6)
    habit = all(
        all(t[1] == expected for t in getattr(r["usual"], s)[prefix]) and
        sum(map(elapsed, getattr(r["usual"], s)[prefix])) <
        sum(map(elapsed, getattr(r["now"], s)[prefix]))
        for r in boards for s, expected in (("a", 1), ("b", 0)))
    passive = (first.a[:e+1] == second.a[:e+1] and
               all(all(x[1] == 1 for x in r["usual"].a[4:start]) and
                   all(x[1] == 0 for x in r["usual"].b[:start]) for r in boards))
    stay, away = boards
    truth_stay = all(faster(getattr(stay["keep"], s)[start:], getattr(stay["quit"], s)[start:])
                     for s in "ab")
    truth_away = all(faster(getattr(away["quit"], s)[start:], getattr(away["keep"], s)[start:],
                            s == "a") for s in "ab")
    rise = all(faster(getattr(r["usual"], s)[start:], getattr(r["keep"], s)[start:],
                      r is away and s == "a")
               for r in boards for s in "ab")
    intact = all(elapsed(x) <= elapsed(y) for s in "ab"
                 for x, y in zip(getattr(second, s)[start:], getattr(away["keep"], s)[start:]))
    wrong = any(x[1] == 0 for x in first.a[start:])
    retire = all(x[1] == 0 for x in second.a[start+1:])
    good = habit and passive and truth_stay and truth_away and rise and intact and not wrong and retire
    signal = first_index(visible(first.a[:i], x[0]) != visible(second.a[:i], y[0])
                         for i, (x, y) in enumerate(zip(first.a, second.a)))
    choice = fork(first.a, second.a)
    if choice != "" and (signal == "" or choice < signal):
        raise ArithmeticError("decision precedes local evidence")
    result = dict(pair=pair.key, effective=1+pair.load-pair.lead, habit=int(habit),
                  passive=int(passive), need=int(truth_stay), free=int(truth_away),
                  hit_stay=first.hits[e], hit_away=second.hits[e],
                  physical=first_index(x[3] != y[3] for x, y in zip(first.a, second.a)),
                  visible=signal, choice=choice, wrong=int(wrong), retired=int(retire),
                  no_worse=int(rise), intact=int(intact), success=int(good))
    for world, r in zip(("stay", "away"), boards):
        a = r["usual"].a
        stop = first_index(i >= start and x[1] == 0 for i, x in enumerate(a))
        back = first_index(stop != "" and i > stop and x[1] == 1 for i, x in enumerate(a))
        result.update({world+"_read": first_receipt(a, e+1), world+"_stop": stop,
                       world+"_back": back, world+"_load": a[e+1][3]-a[e+1][2]})
        for arm in ("hide", "message", "cool", "body", "other"):
            result[world+"_"+arm] = fork(a, r[arm].a)
    return result


def compare(counter, current, old):
    """Add one side. Gains and losses by work item cannot cancel."""
    counter["n"] += 1
    counter["jobs"] += len(current)
    total, worst, late = costs(current)
    t0, w0, l0 = costs(old)
    counter["total"] += total
    counter["late"] += late
    counter["worst"] = max(counter["worst"], worst)
    counter["net"] += t0-total
    counter["hurt"] += total > t0 or worst > w0 or late > l0
    counter["better"] += total < t0 and worst <= w0 and late <= l0
    counter["worse_peak"] += worst > w0
    counter["more_late"] += late > l0
    for x, y in zip(current, old):
        diff = elapsed(y) - elapsed(x)
        counter["faster"] += diff > 0
        counter["slower"] += diff < 0
        counter["saved"] += max(0, diff)
        counter["lost"] += max(0, -diff)
        counter["wait"] += x[1]
        counter["setup"] += x[2]-x[0]-x[1]
        counter["process"] += x[3]-x[2]
        counter["notice"] += x[4]-x[3]


COMPARISONS = (("all", "keep", "plain"), ("all", "usual", "keep"),
               ("all", "usual", "plain"), ("all", "usual", "now"),
               ("post", "usual", "keep"), ("post", "quit", "keep"),
               ("post", "usual", "quit"), ("post", "hide", "usual"),
               ("post", "message", "usual"), ("post", "body", "usual"),
               ("post", "cool", "usual"), ("post", "other", "usual"))


def bills(counters, pair, shifted, runs):
    for window, arm, ref in COMPARISONS:
        i = pair.event+2 if window == "post" else 0
        for s in "ab":
            label = int(shifted), window, arm, ref, s
            if label not in counters:
                counters[label] = Counter()
            compare(counters[label], getattr(runs[arm], s)[i:], getattr(runs[ref], s)[i:])


def account_table(counters):
    return table([dict(zip(("away", "window", "arm", "ref", "side"), key)) | dict(vals)
                  for key, vals in counters.items()])
