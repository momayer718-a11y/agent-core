"""Ticket-level evidence chosen by adaptive comparison of response rules."""

from itertools import combinations_with_replacement, product

_FLAGS = tuple(product((False, True), repeat=5))
_FULL = (1 << 32) - 1
_FIELDS = tuple(sum(1 << i for i in range(32) if i & (1 << j)) for j in range(5))


def _selector(bits, field=0):
    """Expand a 32-bit characteristic set using cofactor simplification."""
    half = 1 << (4 - field)
    if bits == 0:
        return False
    if bits == (1 << (2 * half)) - 1:
        return True
    lo = bits & ((1 << half) - 1)
    hi = bits >> half
    if lo == hi:
        return _selector(lo, field + 1)
    if field == 4:
        return field if hi else ("not", field)
    a, b = _selector(lo, field + 1), _selector(hi, field + 1)
    neg = ("not", field)
    if a is False:
        return field if b is True else ("and", field, b)
    if a is True:
        return neg if b is False else ("or", neg, b)
    if b is False:
        return ("and", neg, a)
    if b is True:
        return ("or", field, a)
    return ("or", ("and", neg, a), ("and", field, b))


def _fold(op, parts):
    parts = list(parts)
    if not parts:
        return op == "and"
    while len(parts) > 1:
        rest = [parts[-1]] if len(parts) % 2 else []
        parts = [(op, a, b) for a, b in zip(parts[::2], parts[1::2])] + rest
    return parts[0]


def _atom(n, bits):
    return ("atleast", n, _selector(bits))


def _mixed(bits):
    return ("and", _atom(1, bits), _atom(1, _FULL ^ bits))


def _buckets(mask):
    return tuple(
        sum(1 << i for i in range(32) if (i & mask) == key)
        for key in range(32)
        if (key & mask) == key
    )


def _expr(model):
    name, arg = model
    if name == "none":
        return False
    if name == "count":
        return _atom(arg, _FULL)
    if name == "two":
        return _atom(2, arg)
    if name == "mix":
        return _mixed(arg)
    if name == "same":
        return _fold("or", (_atom(2, b) for b in _buckets(arg)))
    if name == "roles":
        a, b = arg
        return ("and", _atom(2, a | b), ("and", _atom(1, a), _atom(1, b)))
    return _fold(name, (_mixed(b) for j, b in enumerate(_FIELDS) if arg & (1 << j)))


def _catalog(negative):
    """Plan interventions without consulting the oracle.

    A hypothesis is represented by an integer, one bit per proposed bag.
    Keep the simplest representative of indistinguishable answers.
    """
    bags = list(combinations_with_replacement(negative, 2))
    for n in range(3, 13):
        for i in (0, len(negative) // 2, len(negative) - 1):
            bags.append((negative[i],) * n)
        bags.append(tuple(negative[i % len(negative)] for i in range(n)))
    for i in range(len(negative)):
        bags.append(tuple(negative[(i + j) % len(negative)] for j in (0, 1, 3)))
        bags.append(tuple(negative[(i + j) % len(negative)] for j in (0, 2, 4, 7)))
    bags.append(tuple(negative))
    bags.append(tuple(negative) * 2)
    support = [
        (sum(1 << i for i in set(b)), sum(1 << i for i in set(b) if b.count(i) > 1))
        for b in bags
    ]
    universe = (1 << len(bags)) - 1
    masks = {}

    def hits(bits):
        if bits not in masks:
            one = two = 0
            for j, (seen, twins) in enumerate(support):
                present = bits & seen
                if present:
                    one |= 1 << j
                    if bits & twins or present & (present - 1):
                        two |= 1 << j
            masks[bits] = one, two
        return masks[bits]

    candidates = {}

    def include(name, arg, signature, weight):
        if signature not in candidates or candidates[signature][0] < weight:
            candidates[signature] = weight, (name, arg)

    include("none", 0, 0, 64)
    for n in range(2, 13):
        include(
            "count",
            n,
            sum(1 << i for i, b in enumerate(bags) if len(b) >= n),
            32 if n == 2 else 9,
        )
    varied = []
    literals = []
    for col in _FIELDS:
        varied.append(hits(col)[0] & hits(_FULL ^ col)[0])
        for lit in (col, _FULL ^ col):
            literals.append(lit)
            include("two", lit, hits(lit)[1], 14)
    for mask in range(1, 32):
        width = mask.bit_count()
        any_diff, every_diff, parity = 0, universe, 0
        for j, signature in enumerate(varied):
            if mask & (1 << j):
                any_diff |= signature
                every_diff &= signature
                parity ^= _FIELDS[j]
        include("or", mask, any_diff, 24 if width in (1, 5) else 6)
        include("and", mask, every_diff, 3)
        include("mix", parity, hits(parity)[0] & hits(_FULL ^ parity)[0], 7)
        repeat = 0
        for bucket in _buckets(mask):
            repeat |= hits(bucket)[1]
        include("same", mask, repeat, 19 if width in (1, 5) else 3)
    for i, a in enumerate(literals + [_FULL]):
        for b in literals[:i]:
            joint = hits(a)[0] & hits(b)[0] & hits(a | b)[1]
            include("roles", (a, b), joint, 4)
    # Middle three columns vary independently among historical negative rows.
    # Learn arbitrary two-way groupings in that subspace, up to label exchange.
    for partition in range(1, 128):
        tags = sum(
            1 << i for i in range(32) if (partition << 1) & (1 << ((i >> 1) & 7))
        )
        include("mix", tags, hits(tags)[0] & hits(_FULL ^ tags)[0], 1)
    return bags, candidates


def _choose(negative, probe, remaining):
    bags, models = _catalog(negative)
    # Test the returned pair afresh at each site. Do not import its label.
    first = True
    while remaining and len(models) > 1:
        remaining -= 1
        # A depth-d binary decision tree has at most 2**d leaves. Avoid
        # overflowing either child on high-priority rules, then split weight.
        cap = 1 << remaining
        priority = sorted(models.items(), key=lambda pair: -pair[1][0])[
            : min(240, 2 * cap)
        ]
        total = sum(w for sig, (w, m) in priority)

        def rank(i):
            bit = 1 << i
            count = load = 0
            for sig, (weight, _) in priority:  # noqa: B023
                if sig & bit:
                    count += 1
                    load += weight
            overload = max(0, count - cap, len(priority) - count - cap)  # noqa: B023
            return overload, abs(total - 2 * load), len(bags[i])  # noqa: B023

        i = (
            bags.index((0, 2))
            if first and (0, 2) in bags
            else min(range(len(bags)), key=rank)
        )
        first = False
        answer = probe(bags[i])
        if answer is None:
            return None
        bit = 1 << i
        models = {s: pair for s, pair in models.items() if bool(s & bit) == answer}
    if not models:
        return None
    return max(models.values(), key=lambda pair: pair[0])[1]


def _get_known(history):
    evidence = {}
    for (now, events), flags, label in history:
        start = min(t for k, t in events if k == "C")
        if now <= start + 10 or any(k == "H" and t <= start + 10 for k, t in events):
            continue
        rows = [f for (k, t), f in zip(events, flags) if k == "A" and t <= start + 10]
        if len(rows) == 1:
            evidence.setdefault(rows[0], set()).add(not label)
    return {
        i: next(iter(evidence[f]))
        for i, f in enumerate(_FLAGS)
        if f in evidence and len(evidence[f]) == 1
    }


def _predictor(full, model):
    def predict(ticket, reading):
        now, events = ticket
        deadline = min(t for k, t in events if k == "C") + 10
        if now <= deadline or any(k == "H" and t <= deadline for k, t in events):
            return False
        n = sum(k == "A" and t <= deadline for k, t in events)
        if n == 0:
            return True
        if model and model[0] == "count" and n >= model[1]:
            return False
        if reading is None:
            return None
        if model is not None or (full and n == 1):
            return not reading
        if not reading:
            return None
        return n == 1

    return predict


def learn(history, ask):
    known = _get_known(history)
    left = 24

    def probe(bag):
        nonlocal left
        if left <= 0:
            return None
        left -= 1
        events = (("C", 0),) + tuple(
            ("A", 3 if i % 2 == 0 else 7) for i in range(len(bag))
        )
        answer = ask((16, events), (None,) + tuple(_FLAGS[i] for i in bag))
        if answer is None:
            left = 0
            return None
        return not answer

    for i in range(32):
        if i not in known:
            result = probe((i,))
            if result is None:
                break
            known[i] = result
    pos = sum(1 << i for i in known if known[i])
    neg = tuple(i for i in range(32) if known.get(i) is False)
    full = len(known) == 32
    model = None
    if full and left:
        model = _choose(neg, probe, left) if neg else ("none", 0)
    base = _atom(1, pos)
    if model is not None:
        expr = base if model[0] == "none" else ("or", base, _expr(model))
    elif full:
        expr = base
    else:
        # Make the public number of bot events select the proof requested.
        many = _atom(2, _FULL)
        invalid = _atom(1, sum(1 << i for i in neg))
        expr = ("or", ("and", ("not", many), invalid), ("and", many, base))
    return expr, _predictor(full, model)
