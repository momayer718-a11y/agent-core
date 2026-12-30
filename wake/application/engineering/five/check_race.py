"""Replay writer races and paired/unpaired decisions without process or grading code."""

from collections import Counter

from check_new import MAIN, shapes
import reference as ref


def evidence(captures):
    ref.TEST.assertEqual(len(captures), 16)
    summary = Counter()
    for sample in captures:
        ref.TEST.assertEqual([len(v) for v in sample["codes"]], [16, 16])
        codes = sample["codes"]
        order = ""
        movies = [[], []]
        for k in range(16):
            a, b = codes[0][k], codes[1][k]
            ref.TEST.assertIn((a, b), ((0, 5), (5, 0), (0, 517), (517, 0)))
            first = int(a != 0)
            order += str(first)
            summary.update({"first_"+str(first): 1, "busy_"+str(a+b): 1})
            for side, code in enumerate((a, b)):
                t = 8*k
                start = t if not code else t+2
                movies[side].append([k, t, t, start, start+1])
        trace = ref.model(["later", "0"*16, "0"*16, order], None, "now")[0]
        ref.same(sample, dict(order=order, codes=codes, rows=movies, digest=trace[-1]))
    summary["unique"] = len({r["order"] for r in captures})
    return summary


def interval(arms, candidate):
    """Integer splits of baseline simultaneous losses compatible with joint improvement."""
    sizes = ref.metrics(ref.decode(candidate))
    n = len(candidate[0])
    total_losses = len(arms[2])-arms[2].count(".")
    if max(row[1] for row in sizes) > 3:
        return range(0)
    left, right = [(row[0]-n)//2 + 1 for row in sizes]
    return range(left, total_losses-right+1)


def verify_pairs(records, actual):
    for label in MAIN:
        baseline = [entry["arms"]["now"] for entry in records]
        trial = [entry["arms"][label] for entry in records]
        dates = [entry["case"][3] for entry in records]
        splits = [word[2].count("0") for word in baseline]
        predicted = [interval(pre, post) for pre, post in zip(baseline, trial)]
        qualified = [s in r for s, r in zip(splits, predicted)]
        old = [ref.metrics(ref.decode(x)) for x in baseline]
        new = [ref.metrics(ref.decode(x)) for x in trial]
        predicted_grid, cyclic, pairs = Counter(), Counter(), []
        for j, acceptable in enumerate(predicted):
            for i in range(j%36, len(records), 36):
                answer = splits[i] in acceptable
                ref.TEST.assertEqual(answer, ref.wins(old[i], new[j]))
                saved = sum(v[0] for v in old[j])-sum(v[0] for v in new[j])
                change = 2*(splits[i]-splits[j])
                delta = dict(count=1, paired=int(qualified[j]), reported=int(answer),
                    false_gain=int(answer and not qualified[j]), hidden_gain=int(qualified[j] and not answer),
                    change_for_base=int(answer != qualified[i]), paired_net=saved, reported_net=saved,
                    left_difference=change, right_difference=-change, equal_order=int(dates[i]==dates[j]),
                    same_totals=int(change == 0))
                predicted_grid.update(delta)
                if (j-i)%len(records) == 36:
                    cyclic.update(delta)
                    pairs.append([i, j, int(qualified[j]), int(answer), int(qualified[i]), change])
        ref.same(actual[label], dict(cycle=cyclic, grid=predicted_grid, paired_indices=sorted(pairs)))
    ref.same(sorted(actual), sorted(MAIN))


def check_steps(records, observed):
    combined = {}
    for name in MAIN:
        counts = [Counter() for _ in range(4)]
        total = Counter()
        for rec in records:
            base, trial = rec["arms"]["now"], rec["arms"][name]
            first = rec["case"][-1]
            old, new = ref.decode(base), ref.decode(trial)
            for s in (0, 1):
                for k, c in enumerate(trial[s]):
                    held = int(c in "345")
                    peer = int(rec["case"][2-s][k]) + int(trial[1-s][k] in "345")
                    gap = peer - int(rec["case"][1+s][k])
                    lead = int(first[k]) == s
                    deserves_delay = gap == 0 and not lead
                    extra = 1+2*int(gap == 1 and not lead)
                    penalty = 0 if held == deserves_delay else extra
                    row = counts[k//4]
                    row.update(dict(jobs=1, waits=held,
                        helpful_wait=int(held and deserves_delay), costly_wait=int(held and not deserves_delay),
                        missed_wait=int(not held and deserves_delay), timely_now=int(not held and not deserves_delay),
                        peer_gain_wait=int(held and gap == 0 and lead),
                        peer_loss_wait=int(held and gap == 1 and lead), regret=penalty,
                        baseline_saving=old[s][k]-new[s][k],
                        wait_on_loss=int(held and old[s][k] == 3), wait_elsewhere=int(held and old[s][k] == 1)))
            diff, _ = ref.difference(rec["case"], base, trial)
            total.update(dict(count=1, only_wait_on_loss=diff["each_safe"], both_use_wait=diff["itemwise_joint"],
                              some_other_wait=diff["some_slower"], joint=diff["joint"],
                              itemwise_joint=diff["itemwise_joint"]))
        combined[name] = {"segments": counts, "whole": total}
    ref.same(observed, combined)


def verify_histories(records, expected):
    for label in MAIN:
        groups = {}
        for i, record in enumerate(records):
            case = record["case"]
            run = record["arms"][label]
            for k, winner in enumerate(case[3]):
                for side in (0, 1):
                    past = (case[1+side][:k+1], run[side][:k])
                    gap = int(case[2-side][k]) + int(run[1-side][k] in "345") - int(case[1+side][k])
                    loses = int(winner) != side
                    best = int(loses and gap == 0)
                    margin = 3 if loses and gap == 1 else 1
                    selected = int(run[side][k] in "345")
                    groups.setdefault(past, []).append((best, margin, selected, [i, side, k]))
        items = [Counter() for _ in range(4)]
        witnesses = [[] for _ in range(4)]
        for (arrivals, code), values in groups.items():
            segment = len(code)//4
            c = Counter()
            w = Counter()
            positions = [[], []]
            mistakes = losses = 0
            for best, margin, selected, place in values:
                c[best] += 1
                w[best] += margin
                positions[best].append(place)
                if selected != best:
                    mistakes += 1
                    losses += margin
            multi = len(c) == 2
            items[segment].update(dict(contexts=1, jobs=len(values),
                ambiguous_contexts=int(multi), ambiguous_jobs=len(values)*int(multi),
                fewest_errors=min(c[0], c[1]), errors=mistakes,
                least_excess=min(w[0], w[1]), excess=losses))
            if multi:
                witnesses[segment].append([min(part) for part in positions])
        examples = [min(part, default=None) for part in witnesses]
        ref.same(dict(segments=items, examples=examples), expected[label])
    ref.same(sorted(expected), sorted(MAIN))


def third(samples, data, scores, alignment, steps, histories):
    counts = evidence(samples)
    grid = [["later", a*4, b*4, sample["order"]] for sample in samples
            for a in shapes(1) for b in shapes(1)]
    ref.TEST.assertEqual(len(grid), 576)
    ref.verify(grid, MAIN, data, scores)
    verify_pairs(data, alignment)
    check_steps(data, steps)
    verify_histories(data, histories)
    return counts
