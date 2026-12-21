"""Learn a one-bit response test and apply it to unordered ticket snapshots."""

from itertools import product

_UNIVERSE = tuple(product((False, True), repeat=5))


def _compile(table, field=0):
    """Successive cofactors in product order. Use identity for Boolean leaves."""
    if len(table) == 1:
        return table[0]
    mid = len(table) // 2
    low = _compile(table[:mid], field + 1)
    high = _compile(table[mid:], field + 1)
    if low is high or (type(low) is type(high) and low == high):
        return low
    neg = ("not", field)
    if low is False:
        return field if high is True else ("and", field, high)
    if low is True:
        return neg if high is False else ("or", neg, high)
    if high is False:
        return ("and", neg, low)
    if high is True:
        return ("or", field, low)
    return ("or", ("and", neg, low), ("and", field, high))


def _extract(history):
    """Isolate a single bot's effect, away from same-minute ambiguity."""
    seen = {}
    for (now, events), flags, breach in history:
        customers = [t for k, t in events if k == "C"]
        start = min(customers)
        if len(customers) != 1 or now <= start + 10:
            continue
        if any(k == "H" and t <= start + 10 for k, t in events):
            continue
        bots = [(t, f) for (k, t), f in zip(events, flags) if k == "A"]
        if len(bots) == 1 and start < bots[0][0] <= start + 10:
            seen.setdefault(bots[0][1], set()).add(not breach)
    return {f: next(iter(values)) for f, values in seen.items() if len(values) == 1}


def _temporal(probe, known):
    """Distinguish alternate event semantics by matched tiny interventions."""
    yes = next((f for f in _UNIVERSE if known.get(f) is True), None)
    no = next((f for f in _UNIVERSE if known.get(f) is False), None)
    same_h = probe(("H", 0, None)) is not True
    same_a = yes is None or probe(("A", 0, yes)) is not True
    repeat = probe(("H", 1, None), ("C", 3, None)) is True
    mode, tie_any = "any", True
    if yes is not None and no is not None:
        earlier = probe(("A", 1, yes), ("A", 2, no))
        later = probe(("A", 1, no), ("A", 2, yes))
        if earlier is not None and later is not None:
            mode = {
                (False, False): "any",
                (True, True): "all",
                (False, True): "first",
                (True, False): "last",
            }[earlier, later]
        tie_any = probe(("A", 1, yes), ("A", 1, no)) is not True
    return same_h, same_a, repeat, mode, tie_any


def _breach(ticket, values, temporal):
    now, events = ticket
    same_h, same_a, repeat, mode, tie_any = temporal
    starts = {t for k, t in events if k == "C"}
    if not repeat:
        starts = (min(starts),)
    for start in starts:
        end = start + 10
        if now <= end or any(
            k == "H" and start + (not same_h) <= t <= end for k, t in events
        ):
            continue
        groups = {}
        for (k, t), valid in zip(events, values):
            if k == "A" and start + (not same_a) <= t <= end:
                groups.setdefault(t, []).append(valid)
        if not groups:
            return True
        combine = any if tie_any else all
        if mode in ("first", "last"):
            index = min(groups) if mode == "first" else max(groups)
            covered = combine(groups[index])
        else:
            across = any if mode == "any" else all
            covered = across(combine(group) for group in groups.values())
        if not covered:
            return True
    return False


def _predictor(temporal, decode):
    def predict(ticket, readings):
        # Each temporal model is monotone in each qualifying response.
        decoded = tuple(decode[b] for b in readings)
        pessimistic = _breach(ticket, tuple(x is True for x in decoded), temporal)
        optimistic = _breach(ticket, tuple(x is not False for x in decoded), temporal)
        return pessimistic if pessimistic == optimistic else None

    return predict


def learn(history, ask):
    known = _extract(history)
    left = 24

    def probe(*extra):
        nonlocal left
        if not left:
            return None
        left -= 1
        rows = (("C", 0, None),) + extra
        verdict = ask(
            (14, tuple((k, t) for k, t, _ in rows)),
            tuple(flags for _, _, flags in rows),
        )
        if verdict is None:  # service unavailable for this learn call
            left = 0
        return verdict

    for flags in _UNIVERSE:
        if flags not in known:
            verdict = probe(("A", 1, flags))
            if verdict is None:
                break
            known[flags] = not verdict
    temporal = _temporal(probe, known)

    # Incomplete supervision gives three classes but only one transmitted bit.
    # Preserve one class exactly, choosing by coverage on historical tickets.
    def strategy(collapse):
        coding = {f: known.get(f, collapse) for f in _UNIVERSE}
        decode = {False: False, True: True, None: None}
        if len(known) != len(_UNIVERSE):
            decode[collapse] = None
        elif len(set(known.values())) == 1:
            decode[None] = next(iter(known.values()))
        predict = _predictor(temporal, decode)
        return coding, predict

    def coverage(pair):
        coding, predict = pair
        return sum(
            predict(ticket, tuple(coding.get(f) for f in flags)) is label
            for ticket, flags, label in history
        )

    best = strategy(False)
    if len(known) != len(_UNIVERSE):
        best = max(best, strategy(True), key=coverage)
    coding, predict = best
    return _compile(tuple(coding[f] for f in _UNIVERSE)), predict
