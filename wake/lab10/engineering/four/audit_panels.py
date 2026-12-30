"""Independent chronological, control and cost audit of both main panels."""

from collections import Counter, defaultdict

from audit_motion import (BASIC, TRANSFER, cases, digest, digit, eq, exact, match_history,
                          rows, trial)


def where(code):
    choices = [j for j, marker in enumerate(code) if marker.isalpha()]
    if not choices:
        return None, None
    j = min(choices)
    changes = [i for i in range(j+1, len(code)) if code[i].lower() != code[j].lower()]
    return j, min(changes, default=None)


def attribution(rowsum, predictions, notes, calls, late, truth):
    seats = {q: j for j, q in enumerate(".ab")}
    seats["!"] = 0
    t = min(late, default=None)
    for method, seq in predictions.items():
        c = rowsum[method]
        first, lost = where(seq)
        notes[method] = digit(first)
        notes[method + "_lost"] = digit(lost)
        correct = set(calls) - set(late)
        stopped = {i for i in calls if seq[i].isupper()}
        chosen = {j: seats[seq[j].lower()] for j in calls if seq[j].isalpha()}
        c.update(runs=1, jobs=len(calls), wrong=len(late), correct=len(correct), holds=len(stopped),
                 saved=len(stopped.intersection(late)), false_stop=len(stopped & correct),
                 left=len(set(late) - stopped), keep=len(correct - stopped),
                 first_any=int(first is not None), withdrawn=int(lost is not None),
                 job_picks=len(chosen), job_partial=sum(truth[i] == 3 for i in chosen),
                 job_right=sum(truth[i] == val for i, val in chosen.items()),
                 job_wrong=sum(truth[i] not in (val, 3) for i, val in chosen.items()))
        if t is None:
            c.update(clean=1, clean_stop=len(stopped), clean_touched=int(bool(stopped)))
            continue
        affected, busy = truth[t], notes["queue"]
        c["cause" + str(affected)] += 1
        c[notes["why"]] += 1
        c.update(error_runs=1, queue_tie=int(busy == 0),
                 unique_queue=int(affected in (1, 2) and affected == busy),
                 opposite_queue=int({busy, affected} == {1, 2}))
        if first is not None and first <= t:
            c["first_wrong"] += int(affected not in (3, seats[seq[first].lower()]))
        if t not in chosen:
            c["missing_choice"] += 1
            c["undecided" if seq[t] == "." else "conflict"] += 1
            continue
        right = chosen[t] == affected
        c.update(pre=1, queue_picks=int(busy != 0), queue_right=int(busy == chosen[t]),
                 right=int(right), wrong_line=int(not right and affected != 3),
                 partial=int(affected == 3), stop_first=int(t in stopped))
        if affected in (1, 2):
            c["uniform2"] += 1
            for control in ("recent", "most"):
                alt = predictions[control][t].lower()
                options = [alt, alt] if alt in "ab" else ["a", "b"]
                c[control+"2"] += sum(seats[v] == affected for v in options)
        if right:
            same = "ab"[affected-1]
            # Continuous run immediately preceding the decision at T.
            lead = len(seq[:t]) - len(seq[:t].lower().rstrip(same))
            c["lead" + str(lead)] += 1
            c.update(lead_total=lead, spare=int(lead > 0), routed_stop=int(t in stopped),
                     right_no_stop=int(t not in stopped),
                     routed_spare=int(t in stopped and t > 0 and seq[t-1] == same.upper()))


def verify_counts(item, expected):
    # Every listed column must match, as must every nonzero counter.
    for name, value in item.items():
        eq(int(value), expected[name], name)
    eq(set(k for k in expected if expected[k]) - set(item), set(), "unpublished counters")
    eq(expected["runs"], expected["error_runs"] + expected["clean"], "partition")
    eq(expected["error_runs"], expected["pre"] + expected["missing_choice"], "selection")
    eq(expected["pre"], expected["wrong_line"] + expected["right"] + expected["partial"], "truth")
    eq(expected["jobs"], sum(expected[k] for k in ("keep", "saved", "false_stop", "left")),
       "joint outcome")


def replay(stage, kind, summary):
    methods = BASIC if stage == "dev" else TRANSFER
    wire, pre, clock, log = (rows(stage+"_"+kind+"_"+name) for name in ("wire", "pre", "timing", "log"))
    buf = []
    n = blocks = 0

    def check_batch():
        nonlocal blocks
        exact(next(log), dict(start=n-len(buf), n=len(buf), digest=digest(buf)), "PQR")
        buf.clear()
        blocks += 1

    for i, word, gate, x, y, output, masks in cases(stage):
        modes = "ndge" if stage == "hold" and gate in ("X", "Y") else "n"
        for mode in modes:
            group = summary[kind, gate, mode]
            for names in ("xy", "yx"):
                received, actions, times = next(wire), next(pre), next(clock)
                parts, timeline, calls, late, truth = trial(word, x, y, output, masks, names, mode, kind)
                exact(received, dict(run=n, case=i, names=names, mode=mode, wire="".join(parts)), "wire")
                choice = match_history(parts, kind, methods)
                exact(actions, dict(run=n, **choice), (stage, kind, n, "choices"))
                attribution(group, choice, timeline, calls, late, truth)
                exact(times, dict(run=n, **timeline), (stage, kind, n, "timing"))
                buf.append([("".join(choice[m][j] for m in methods), p[0], p[1:])
                            for j, p in enumerate(parts)])
                if names == "xy":
                    normal = choice
                else:
                    flip = str.maketrans("aAbB", "bBaA")
                    eq({k: s.translate(flip) for k, s in normal.items()}, choice, "exchange names")
                n += 1
                if len(buf) == 384:
                    check_batch()
    if buf:
        check_batch()
    for source in (wire, pre, clock, log):
        eq(next(source, None), None, "excess observations")
    eq((n, blocks), (40960, 107) if stage == "dev" else (61072, 160), "panel size")
    print("independent queues, observations, choices, clocks", stage, kind, n, "logs", blocks,
          flush=True)


def check(stage):
    summary = defaultdict(lambda: defaultdict(Counter))
    for kind in ("cart", "slide"):
        replay(stage, kind, summary)
    expected = {(*k, method): totals for k, group in summary.items() for method, totals in group.items()}
    for r in rows(stage+"_scores"):
        key = tuple(r.pop(item) for item in ("kind", "gate", "mode", "method"))
        verify_counts(r, expected.pop(key))
    eq(len(expected), 0, "missing scores")
    print("independent timing baselines and costs", stage, flush=True)


if __name__ == "__main__":
    for label in ("dev", "hold"):
        check(label)
