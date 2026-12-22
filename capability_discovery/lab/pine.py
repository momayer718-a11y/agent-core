"""Learn two separately routed binary sensors from a fresh batch."""

from itertools import permutations, product


def _build(rows):
    # Treat the two symbols as a local alphabet. Even their order can be wrong.
    keys = set.intersection(*(set(frame) for _, _, frame in rows))
    codes = {}
    for key in sorted(keys):
        values = sorted({frame[key] for _, _, frame in rows})
        if len(values) == 2:
            codes[key] = {value: bit for bit, value in enumerate(values)}

    # The same bit copied onto two outputs cannot serve two independent goals.
    # Require witnesses of both agreement and disagreement in the new batch.
    hypotheses = []
    for left, right in permutations(codes, 2):
        pairs = {(frame[left], frame[right]) for _, _, frame in rows}
        if len(pairs) == 4:
            for a, b in product((0, 1), repeat=2):
                hypotheses.append(((left, a), (right, b)))
    return codes, hypotheses


def _predict(rule, frame, codes):
    key, flip = rule
    return codes[key][frame[key]] ^ flip


def _probe(rows, codes, hypotheses, goal, previous):
    """Split remaining predictions. Prefer a controlled contrast to an arbitrary tie."""
    rules = sorted({h[goal] for h in hypotheses})

    def quality(row):
        index, _, frame = row
        ones = sum(_predict(rule, frame, codes) for rule in rules)
        split = min(ones, len(rules) - ones)
        if not previous:
            return split, 0, 0, -index
        last, label = previous[0]
        change = sum(_predict(r, frame, codes) != label for r in rules)
        fixed = sum(frame[k] == last[k] for k in frame.keys() & last.keys())
        return split, change, fixed, -index

    options = [row for row in rows if row[1] == goal]
    if not options:
        return None
    best = max(options, key=quality)
    split, change, *_ = quality(best)
    if previous and not (split or change):
        return None
    return best


def _old_polarity(history, cue, codes):
    # A historical tie between routes can still support a common polarity.
    if len(codes) != 2:
        return None
    signs = set()
    for goal in (0, 1):
        rows = [r for r in history if r["cue"] == cue and r["goal"] == goal]
        for key, code in codes.items():
            if {r["frame"].get(key) for r in rows} != set(code):
                return None
            signs.update(code[r["frame"][key]] ^ r["label"] for r in rows)
    return next(iter(signs)) if len(signs) == 1 else None


def calibrate(history, pool, ask, limit):
    # History can be confounded even when its observed agreement is perfect.
    groups = {}
    for i, row in enumerate(pool):
        groups.setdefault(row["cue"], []).append((i, row["goal"], row["frame"]))

    batches = []
    for cue in sorted(groups, key=lambda c: (-len(groups[c]), c)):
        rows = groups[cue]
        codes, candidates = _build(rows)
        if not candidates:
            continue
        # Vary which goal is directly identified across cue groups.
        first = len(batches) % 2
        if not any(g == first for _, g, _ in rows):
            first ^= 1
        batches.append((cue, rows, codes, candidates, first, [[], []]))

    # Resolve a route and polarity together, then measure the other polarity.
    # Spare labels are used to challenge the inferred complementary routing.
    old = {_old_polarity(history, cue, codes) for cue, _, codes, *_ in batches}
    can_pool = (
        len(batches) >= 3
        and len(old) == 1
        and None not in old
        and limit >= 2 * len(batches)
    )
    if can_pool:
        schedule = [(phase, batch) for phase in (0, 1) for batch in batches]
    else:
        # Without a replicated prior, spend three labels for two routes
        # before opening another group. Eight labels can resolve five routes.
        schedule = [(phase, batch) for batch in batches for phase in (0, 1)]
    schedule.extend((2, batch) for batch in batches)
    for phase, (_, rows, codes, candidates, first, observations) in schedule:
        goal = first if phase == 0 else first ^ 1
        seen = observations[goal]
        target = 1 if phase == 1 else 2
        while limit > 0 and candidates:
            rules = {h[goal] for h in candidates}
            if len(seen) >= target and (phase == 1 or len(rules) == 1):
                break
            probe = _probe(rows, codes, candidates, goal, seen)
            if probe is None:
                break
            i, _, frame = probe
            rows.remove(probe)
            label = ask(i)
            limit -= 1
            seen.append((frame, label))
            candidates[:] = [
                h for h in candidates if _predict(h[goal], frame, codes) == label
            ]

    # Limited-budget extrapolation: only transfer a common polarity after
    # directly resolving multiple groups, with both goals represented.
    observed = []
    for _, _, _, candidates, _, observations in batches:
        for g in (0, 1):
            rules = {h[g] for h in candidates}
            if len(rules) == 1 and observations[g]:
                observed.append((g, next(iter(rules))[1]))
    signs = {flip for _, flip in observed}
    shared = (
        can_pool
        and signs == old
        and len(observed) >= len(batches)
        and {g for g, _ in observed} == {0, 1}
        and len(signs) == 1
        and all(batch[3] for batch in batches)
    )
    table = {}
    for cue, _, codes, candidates, _, observations in batches:
        for g in (0, 1):
            rules = {h[g] for h in candidates}
            if shared and not observations[g] and len(codes) == 2:
                rules = {rule for rule in rules if rule[1] in signs}
            if len(rules) == 1:
                key, flip = next(iter(rules))
                table[cue, g] = (key, {v: b ^ flip for v, b in codes[key].items()})

    def read(cue, goal, take):
        plan = table.get((cue, goal))
        if plan is None:
            return None
        action, decode = plan
        return decode.get(take(action))

    return read
