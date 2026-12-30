"""Compare the dated decisions to every frozen proposal, including held ones."""

from collections import Counter, defaultdict
from functools import lru_cache

import machines
from trial import ALL, notes, sheet

COLUMNS = ("runs clean bad_runs early spot after never lead clean_held correct wrong "
           "unanswered pending held saved cost left retained matched_first matched_saved "
           "matched_cost").split()
PAIRS = ("runs bad_runs fake_early inflated_rounds inflated_runs full_over_latest "
         "partial_over_full joint_over_partial earlier_partial earlier_joint "
         "joint_only_early").split()


@lru_cache(maxsize=None)
def control(count, errors):
    """Counts across all cyclic starts, with a matched number of held requests."""
    starts = range(len(errors))
    first = errors.index(True) if any(errors) else -1
    intercepted = saved = 0
    for s in starts:
        chosen = {(s+j) % len(errors) for j in range(count)}
        intercepted += int(first in chosen)
        saved += sum(errors[i] for i in chosen)
    return intercepted, saved, count*len(errors)-saved


def measure(masks, lanes, errors):
    # Two 3-bit decisions each round, with an optional post-trial terminal entry.
    held = [bool(masks[2*i+1] & (1 << lane)) for i, lane in enumerate(lanes)]
    n = len(lanes)
    h = sum(held)
    saved = sum(a and b for a, b in zip(held, errors, strict=True))
    wrong = sum(errors)
    counts = Counter(runs=1, clean=int(not wrong), bad_runs=int(wrong > 0),
                     clean_held=h if not wrong else 0, correct=n-wrong, wrong=wrong,
                     held=h, saved=saved, cost=h-saved, left=wrong-saved,
                     retained=n-wrong-(h-saved))
    start = 2*n+1
    if wrong:
        i = errors.index(True)
        start = next((j for j, mask in enumerate(masks) if mask & (1 << lanes[i])), start)
        if start <= 2*i:
            counts["early"] = 1
            counts["lead"] = i-start//2
        elif start == 2*i+1:
            counts["spot"] = 1
        elif start < 2*n+1:
            counts["after"] = 1
        else:
            counts["never"] = 1
        assert held[i] == (start <= 2*i+1)
    a, b, c = control(h, errors)
    counts.update(matched_first=a, matched_saved=b, matched_cost=c)
    return counts, start


def reports(stage, frozen, plans, episodes):
    index = {(d, s): (profile, {k: tuple(map(int, m)) for k, m in zip(ALL[2:], marks, strict=True)})
             for d, s, _, profile, _, _, _, *marks in plans}
    tally, pairs, lead = defaultdict(Counter), defaultdict(Counter), Counter()
    examples = defaultdict(dict)
    requests = [machines.questions(stage, r) for r in range(1, 13)]
    for device, rid, slot, mode, target, j, perm, values, retired in episodes:
        profile, monitors = index[device, slot]
        lanes = [q[perm] for q in requests]
        proposals = [frozen[device]["rules"][lane]["proposal"] for lane in lanes]
        actual = list(map(int, values.split(".")))
        if None in proposals or None in actual or len(actual) != 12:
            raise ValueError("unexpected missing case needs separate accounting")
        errors = tuple(a != b for a, b in zip(proposals, actual, strict=True))
        feedback = tuple(int(c) for c in retired for _ in range(2))[:-1]
        before = {}
        totals = {}
        for name, masks in {"keep": (0,)*24, "feedback": feedback, **monitors}.items():
            row, start = measure(masks, lanes, errors)
            tally[device, profile, mode, name].update(row)
            before[name], totals[name] = start, row
            if row["early"]:
                lead[device, name, row["lead"]] += 1
        delta = pairs[device, profile, mode]
        delta["runs"] += 1

        def example(label):
            if label not in examples[device]:
                examples[device][label] = {
                    "run": rid, "slot": slot, "profile": profile, "mode": mode,
                    "target": target, "j": j, "queries": lanes, "outcomes": actual,
                    "first_error": errors.index(True)+1 if any(errors) else None,
                    "alarm_index": {k: v if v != 25 else None for k, v in before.items()},
                    "held": {k: v["held"] for k, v in totals.items()}}

        if mode == "clean" and totals["rank"]["cost"]:
            example("rank_false_hold")
        if mode == "twice" and not any(errors) and totals["joint"]["cost"]:
            example("recovered_before_query")
        if not any(errors):
            continue
        delta["bad_runs"] += 1
        if mode == "hidden":
            example("hidden_twin")
        if totals["backfill"]["early"] and not totals["joint"]["early"]:
            delta["fake_early"] += 1
            example("backfill_only")
        if totals["backfill"]["early"] and totals["joint"]["early"]:
            advance = totals["backfill"]["lead"]-totals["joint"]["lead"]
            assert advance >= 0
            delta["inflated_rounds"] += advance
            delta["inflated_runs"] += int(advance > 0)
        for metric, left, right in (("full_over_latest", "row", "latest"),
                                     ("partial_over_full", "partial", "row"),
                                     ("joint_over_partial", "joint", "partial")):
            if totals[left]["early"] and not totals[right]["early"]:
                delta[metric] += 1
                example(metric)
        for metric, left, right in (("earlier_partial", "partial", "row"),
                                     ("earlier_joint", "joint", "partial")):
            if totals[left]["early"] and before[left] < before[right]:
                delta[metric] += 1
                example(metric)
        if totals["joint"]["early"] and before["row"] == 25:
            delta["joint_only_early"] += 1
            example("early_no_complete_witness")

    def tabulate(groups, columns):
        return ((*k, *(row[col] for col in columns)) for k, row in sorted(groups.items()))

    return {
        f"{stage}_scores.csv": sheet("device profile mode method "+" ".join(COLUMNS),
                                      tabulate(tally, COLUMNS)),
        f"{stage}_pairs.csv": sheet("device profile mode "+" ".join(PAIRS), tabulate(pairs, PAIRS)),
        f"{stage}_lead.csv": sheet("device method rounds runs",
                                    ((*k, v) for k, v in sorted(lead.items()))),
        f"{stage}_examples.json": notes(examples),
    }
