"""Comparison of paired worlds under a continuing prior habit."""

from collections import Counter, defaultdict

from book import Ledger, csv_text, files, group
from world import first_difference, interval, receipt, require, visible


MEASURES = ("prior_change false_stop missed late_release hit paid_clean cost_clean lag_clean "
            "harm0 harm1 clean0 clean1 keep_joint0 keep_joint1 now_joint0 now_joint1 "
            "saveF0 saveP0 saveF1 saveP1").split()
INFO = ("calendar event_workF event_workP event_lagF event_lagP "
        "workF lagF workP lagP").split()
SIDE = "distinct same stop0 stop1".split()


def scene(book, i, arm, c, ticks, trials, ordinary, rules):
    f, p, e = 1 - c.first, c.first, c.event
    main = trials["keep"]
    require(all(x.wait for x in main[f][4:]), "habit missing")
    require(not any(x.wait for x in main[p]), "nonconstant first")
    for s in (f, p):
        old = main[s][4:13]
        ref = trials["immediate"][s][4:13]
        require(sum(map(interval, old)) < sum(map(interval, ref)) and
                max(map(interval, old)) <= max(map(interval, ref)) and
                sum(interval(x) > 2 for x in old) <= sum(interval(x) > 2 for x in ref),
                "unhelpful habit")
    stats = {}
    for name in rules:
        row = trials[name]
        require(not any(q.wait for q in row[p]), "unexpected coordination")
        stats[name] = book.add(i, arm, name, trials, f, e + 1)
    a, b = main[f][e], main[p][e]
    delta = []
    for s in (f, p):
        require(all(x == y for j, (x, y) in enumerate(zip(main[s], ordinary[s], strict=True))
                    if e != j), "unexpected changed history")
        delta += [read(main[s][e]) - read(ordinary[s][e]) for read in (interval, receipt)]
    data = (i, arm, *c, book.index(ticks), interval(a), interval(b), receipt(a), receipt(b), *delta)
    return data, stats


def assess(c, key, logs, scores, changes):
    f, mark = 1 - c.first, c.event + 1
    keep = [world["keep"][f] for world in logs]
    test = [world[key][f] for world in logs]
    left, right = [s[key] for s in scores]
    before = int(any(x[:mark] != y[:mark] for x, y in zip(keep, test)))
    wrong = int(any(not job.wait for job in test[0][mark:]))
    missed = int(any(job.wait for job in test[1][mark:]))
    late = int(right["first_stop"] != "" and right["first_stop"] > mark)
    correct = int(not (wrong or missed or before))
    clean = correct * left["keep_clean"] * right["keep_clean"] * right["keep_gain"]
    work = int(clean and all(max(d[::2]) <= 0 for d in changes))
    notices = int(work and all(max(d[1::2]) <= 0 for d in changes))
    if key not in ("immediate", "tail"):
        require(not before, "premature intervention")
    return [first_difference(*keep), int(visible(keep[0]) == visible(keep[1])),
            left["first_stop"], right["first_stop"],
            before, wrong, missed, late, correct, clean, work, notices,
            *(r[metric] for metric in ("keep_harm", "keep_clean", "keep_joint", "now_joint")
              for r in (left, right)),
            *(r["keep_save" + "AB"[s]] for r in (left, right) for s in (f, 1 - f))]


def boundary(records):
    """Count contradictions on the fixed baseline, without action feedback."""
    out = []
    for view in ("received", "decision", "all"):
        groups = defaultdict(Counter)
        for i, arm, c, log in records:
            mark = c.event + 1
            signature = visible(log)
            if view == "received":
                signature = signature[:mark]
            if view == "decision":
                signature = signature[:mark], signature[mark][0]
            groups[signature][arm] += 1
        ambiguous = [r for r in groups.values() if len(r) > 1]
        out.append([view, len(records), len(groups), len(ambiguous),
                    sum(sum(r.values()) for r in ambiguous),
                    sum(min(r.values()) for r in ambiguous)])
    return csv_text("view scenes groups conflicting affected unavoidable", out)


def assemble(tag, grid, rules, family, ordinary, grouping, extra):
    book = Ledger()
    cases, pairs, records = [], [], []
    for i, c in enumerate(grid):
        times, runs = family(c)
        fields = ["id", "rule", *c._fields, *SIDE, *MEASURES]
        costs, stats = [], []
        for arm in (0, 1):
            data, counts = scene(book, i, arm, c, times[arm], runs[arm],
                                 ordinary(c, arm), rules)
            cases.append(data)
            costs.append(data[-4:])
            stats.append(counts)
            records.append((i, arm, c, runs[arm]["keep"][1 - c.first]))
        for key in rules:
            row = [i, key, *c, *assess(c, key, runs, stats, costs)]
            pairs.append(dict(zip(fields, row, strict=True)))
    out = book.tables()
    out.update(cases=csv_text(["id", "arm", *c._fields, *INFO], cases),
               pairs=csv_text(fields, (r.values() for r in pairs)),
               summary=group(pairs, ["rule", "factor", "level"], MEASURES, grouping),
               bounds=boundary(records))
    out.update(extra(records, pairs))
    return files(tag, out)
