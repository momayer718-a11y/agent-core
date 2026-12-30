"""Post hoc scoring of immutable suggestions. No state or future outcomes reach the reader."""

from collections import Counter, defaultdict

from rig import QUERIES, csv_text


COLUMNS = (
    "runs", "clean", "first", "early", "arrival", "after", "missed",
    "right", "wrong", "unanswered", "pending", "held", "saved", "left",
    "cost", "kept", "held_clean", "uniform_first_num", "uniform_saved_num",
    "uniform_cost_num"
)


def initial_loss(trace):
    if len(trace.order) != len(trace.outcomes) or len(trace.order) != len(trace.proposed):
        raise ArithmeticError("incomplete schedule")
    errors = [u != v for u, v in zip(trace.proposed, trace.outcomes)]
    return errors, errors.index(True) if any(errors) else None


def assess(data, lead, trace, mask):
    errors, first = initial_loss(trace)
    n = len(errors)
    if len(mask) != 2 * n + 1 or set(mask) - set("01234567"):
        raise ArithmeticError("invalid decision series")
    queries = [1 << QUERIES.index(q) for q in trace.order]
    stopped = [bool(int(mask[2 * t + 1]) & bit) for t, bit in enumerate(queries)]
    held = sum(stopped)
    wrong = sum(errors)
    saved = sum(s and e for s, e in zip(stopped, errors))
    cost = held - saved
    data.update(runs=1, wrong=wrong, right=n - wrong, held=held, cost=cost,
                kept=n - wrong - cost, saved=saved, left=wrong - saved,
                uniform_saved_num=held * wrong, uniform_cost_num=held * (n - wrong))
    if first is None:
        data.update(clean=1, held_clean=held)
        return
    data.update(first=1, uniform_first_num=held)
    bit = queries[first]
    if int(mask[2 * first]) & bit:
        if not stopped[first]:
            raise ArithmeticError("early warning withdrawn at arrival")
        start = first
        while start and int(mask[2 * (start - 1)]) & bit:
            start -= 1
        lead[first + 1 - start] += 1
        data["early"] += 1
    elif stopped[first]:
        data["arrival"] += 1
    elif int(mask[2 * first + 2]) & bit:
        data["after"] += 1
    else:
        data["missed"] += 1


def fixed(trace):
    """Give a fixed query a place after the scheduled cut, even in quiet runs."""
    return "0" * (2 * trace.cut) + "1" * (2 * (len(trace.order) - trace.cut) + 1)


def grade(rows, names):
    totals, leads = defaultdict(Counter), defaultdict(Counter)
    length = None
    for world, logs in rows.items():
        for trace in logs:
            n = len(trace.order)
            if length is None:
                length = n
            if n != length or set(trace.proposed + trace.outcomes) - set("0123456789"):
                raise ArithmeticError("mixed lengths or missing evidence")
            methods = list(zip(names, trace.masks, strict=True)) + [("fixed_a", fixed(trace))]
            for name, mask in methods:
                key = world, trace.mode, name
                assess(totals[key], leads[key], trace, mask)
    headers = ["world", "mode", "policy", *COLUMNS, "uniform_den"]
    lag = [f"lead_{t}" for t in range(1, length + 1)]
    result = [headers + lag]
    for key, counter in sorted(totals.items()):
        if (counter["early"] != sum(leads[key].values()) or
                sum(counter[k] for k in ("early", "arrival", "after", "missed")) != counter["first"] or
                counter["runs"] * length != counter["kept"] + counter["cost"]
                + counter["left"] + counter["saved"]):
            raise ArithmeticError("incomplete score")
        result.append([*key, *(counter[k] for k in COLUMNS), length,
                       *(leads[key][t] for t in range(1, length + 1))])
    return csv_text(result)


def twins(rows):
    result = [["world", "left", "right", "runs", "same_through_request",
               "different_answer", "no_error_in_either"]]
    for world, traces in sorted(rows.items()):
        pairs = defaultdict(dict)
        for trace in traces:
            pairs[trace.order, trace.site, trace.cut][trace.mode] = trace
        for left, right in (("physical", "meter"), ("hidden", "quiet")):
            equal = split = clean = 0
            for group in pairs.values():
                a, b = group[left], group[right]
                _, t = initial_loss(a)
                n = len(a.order)
                end = n if t is None else t
                if (a.closed[:end + 1] != b.closed[:end + 1]
                        or a.openings[:end + 1] != b.openings[:end + 1]
                        or a.outcomes[:end] != b.outcomes[:end]
                        or a.proposed != b.proposed
                        or any(u[:2 * end + 2] != v[:2 * end + 2]
                               for u, v in zip(a.masks, b.masks, strict=True))):
                    raise ArithmeticError("different public prefixes")
                equal += 1
                if t is None:
                    clean += 1
                else:
                    split += a.outcomes[t] != b.outcomes[t]
            result.append([world, left, right, len(pairs), equal, split, clean])
    return csv_text(result)
