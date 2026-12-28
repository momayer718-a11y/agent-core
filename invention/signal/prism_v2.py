"""Learn a local response policy from singleton and multiset interventions."""

from itertools import combinations, combinations_with_replacement, product

_ROWS = tuple(product((False, True), repeat=5))
_ID = {row: i for i, row in enumerate(_ROWS)}
_FULL = (1 << 32) - 1
_FIELD = tuple(sum(1 << i for i, p in enumerate(_ROWS) if p[j]) for j in range(5))


def _selector(mask, depth=0):
    # Compile a truth table via Shannon expansion. Use identity for constants.
    width = 32 >> depth
    if mask == 0:
        return False
    if mask == (1 << width) - 1:
        return True
    half = width >> 1
    low, high = mask & ((1 << half) - 1), mask >> half
    if low == high:
        return _selector(low, depth + 1)
    lo = _selector(low, depth + 1)
    hi = _selector(high, depth + 1)
    inv = ("not", depth)
    if lo is False:
        return depth if hi is True else ("and", depth, hi)
    if hi is False:
        return inv if lo is True else ("and", inv, lo)
    if lo is True:
        return ("or", inv, hi)
    if hi is True:
        return ("or", depth, lo)
    return ("or", ("and", inv, lo), ("and", depth, hi))


def _atom(k, mask):
    return ("atleast", k, _selector(mask))


def _compile(policy):
    family, value = policy
    if family == "none":
        return False
    if family == "count":
        k, mask = value
        return _atom(k, mask) if k >= 2 else ("and", _atom(2, _FULL), _atom(1, mask))

    def mixed(mask):
        return ("and", _atom(1, mask), _atom(1, _FULL ^ mask))

    parts = [mixed(mask) for mask in value]
    result = parts[0]
    for part in parts[1:]:
        result = (family, result, part)
    return result


def _programs(bad):
    """Generate interactions. A known valid singleton already settles the case."""
    yield ("none", ())
    for k in range(2, 13):
        yield ("count", (k, _FULL))

    def canonical(mask):
        side = mask & bad
        return min(side, bad ^ side)

    varied = [m for m in _FIELD if canonical(m)]
    for mask in varied:
        for signed in (mask, _FULL ^ mask):
            for k in range(1, 13):
                yield ("count", (k, signed))
    for size in range(1, len(varied) + 1):
        for subset in combinations(varied, size):
            # Two different colors under a projection or linear parity.
            parity = 0
            for mask in subset:
                parity ^= mask
            if canonical(parity):
                yield ("or", (parity,))
            if size > 1:
                yield ("or", subset)
                yield ("and", subset)
    for first, second in combinations(varied, 2):
        for left, right in product((first, first ^ _FULL), (second, second ^ _FULL)):
            if canonical(left & right):
                yield ("or", (left & right,))


def _blocks(policy, bad):
    """Maximal subsets of rejected rows on which diversity fails."""
    kind, masks = policy
    if kind == "and":
        cells = {part for m in masks for part in (bad & m, bad & ~m) if part}
        return tuple(
            sorted(x for x in cells if not any(x != y and x & y == x for y in cells))
        )
    cells = [bad]
    for mask in masks:
        cells = [part for c in cells for part in (c & mask, c & ~mask) if part]
    return tuple(sorted(cells))


def _accepts(policy, indices):
    kind, value = policy
    if kind == "none" or len(indices) < 2:
        return False
    if kind == "count":
        k, m = value
        return sum((m >> i) & 1 for i in indices) >= k
    bag = 0
    for i in indices:
        bag |= 1 << i
    combine = any if kind == "or" else all
    return combine(bag & mask and bag & ~mask for mask in value)


def _design(bad):
    """A bit in each column is the model's answer to that experiment."""
    vertices = [i for i in range(32) if bad >> i & 1]
    canonical = {}
    witnesses = set()
    for policy in _programs(bad):
        if policy[0] == "count":
            k, mask = policy[1]
            key = ("count", k, mask & bad)
        else:
            key = _blocks(policy, bad)
            witnesses.update(key)
        canonical.setdefault(key, policy)
    rules = tuple(canonical.values())
    reach = {i: [0] * 13 for i in vertices}
    varied = [0] * 32
    differ = dict.fromkeys(combinations(vertices, 2), 0)
    for index, (kind, value) in enumerate(rules):
        bit = 1 << index
        if kind == "count":
            k, mask = value
            for i in vertices:
                if mask >> i & 1:
                    for n in range(k, 13):
                        reach[i][n] |= bit
        elif kind == "or":
            for i, j in differ:
                if any(((mask >> i) ^ (mask >> j)) & 1 for mask in value):
                    differ[i, j] |= bit
        elif kind == "and":
            # Integer row indices are 5-bit words in product order.
            needed = sum(16 >> _FIELD.index(mask) for mask in value)
            for delta in range(32):
                if delta & needed == needed:
                    varied[delta] |= bit

    columns = {}
    pairs = list(combinations_with_replacement(vertices, 2))
    for n in (2, 6, 4, 9, 3, 5, 7, 8, 10, 11, 12):
        a = n // 2
        b = n - a
        for i, j in pairs:
            counts = reach[i][a] | reach[j][b] | (reach[i][n] & reach[j][n])
            vote = counts | differ.get((i, j), 0) | varied[i ^ j]
            columns.setdefault(vote, (i,) * a + (j,) * b)
    for i, j, k in combinations(vertices, 3):
        x, y, z = reach[i], reach[j], reach[k]
        counts = (
            x[1]
            | y[1]
            | z[1]
            | (x[2] & y[2])
            | (x[2] & z[2])
            | (y[2] & z[2])
            | (x[3] & y[3] & z[3])
        )
        vote = (
            counts
            | differ[i, j]
            | differ[i, k]
            | differ[j, k]
            | varied[(i ^ j) | (i ^ k)]
        )
        columns.setdefault(vote, (i, j, k))

    # Any two different monotone diversity laws disagree on an entire
    # maximal rejected cell of one of them. Include those cells as probes.
    for cell in sorted(witnesses):
        if cell.bit_count() <= 3:
            continue
        group = tuple(i for i in vertices if (cell >> i) & 1)
        vote = sum(1 << j for j, r in enumerate(rules) if _accepts(r, group))
        columns.setdefault(vote, group)
    return rules, columns


def _visible(ticket):
    now, events = ticket
    start = min(t for k, t in events if k == "C")
    if now <= start + 10:
        return None
    bots = []
    for i, (kind, t) in enumerate(events):
        if start <= t <= start + 10:
            if kind == "H":
                return None
            if kind == "A":
                bots.append(i)
    return bots


def _probe(indices):
    # The first two offsets preserve the returned example, further offsets
    # deliberately allow ties and unsorted events, all inside the deadline.
    events = (("C", 80),) + tuple(
        ("A", 80 + (3 + 4 * j) % 11) for j in range(len(indices))
    )
    return (96, events), (None,) + tuple(_ROWS[i] for i in indices)


def _choose(active, columns, budget):
    """Prefer balanced splits after checking both possible continuations."""
    n = active.bit_count()
    if n <= 1:
        return None
    best = min(columns, key=lambda q: abs(n - 2 * (q & active).bit_count()))
    if n <= 3 or budget < 2:
        return best
    memo = {}

    def feasible(bits, depth):
        count = bits.bit_count()
        if count > (1 << depth):
            return False
        if count <= depth + 1:
            return True
        if (bits, depth) in memo:
            return memo[bits, depth]
        for vote in options(bits, depth):
            if feasible(bits & vote, depth - 1) and feasible(bits & ~vote, depth - 1):
                memo[bits, depth] = True
                return True
        memo[bits, depth] = False
        return False

    def options(bits, depth):
        seen = set()
        half = 1 << (depth - 1)
        total = bits.bit_count()
        for vote in columns:
            part = bits & vote
            size = part.bit_count()
            if 0 < size < total and max(size, total - size) <= half:
                key = min(part, bits ^ part)
                if key not in seen:
                    seen.add(key)
                    yield vote

    def works(vote):
        return feasible(active & vote, budget - 1) and feasible(
            active & ~vote, budget - 1
        )

    if works(best):
        return best
    return next((vote for vote in options(active, budget) if works(vote)), best)


def _deliver(good, bad, policy):
    complete = (good | bad) == _FULL
    single_no = not complete and good.bit_count() < bad.bit_count()
    expr = _atom(1, good)
    if single_no:
        # Public multiplicity lets the same bit carry different certificates.
        expr = (
            "or",
            ("and", ("not", _atom(2, _FULL)), ("not", _atom(1, bad))),
            ("and", _atom(2, _FULL), expr),
        )
    threshold = None
    if policy is not None and policy[0] != "none":
        if policy[0] == "count" and policy[1][1] == _FULL:
            threshold = policy[1][0]
        else:
            expr = ("or", expr, _compile(policy))

    def predict(ticket, reading):
        bots = _visible(ticket)
        if bots is None:
            return False
        n = len(bots)
        if n == 0:
            return True
        if (threshold is not None and n >= threshold) or good == _FULL:
            return False
        if reading is None:
            return None
        if n == 1 and single_no:
            return True if not reading else None
        if reading:
            return False
        if complete and (n == 1 or policy is not None):
            return True
        return None

    return expr, predict


def learn(history, ask):
    good = bad = 0
    for ticket, flags, violation in history:
        bots = _visible(ticket)
        if bots is not None and len(bots) == 1:
            bit = 1 << _ID[flags[bots[0]]]
            if violation:
                bad |= bit
            else:
                good |= bit
    if good & bad:
        return None, lambda ticket, reading: None

    remaining = 24
    for i in range(32):
        if (good | bad) >> i & 1:
            continue
        if remaining == 0:
            return _deliver(good, bad, None)
        label = ask(*_probe((i,)))
        remaining -= 1
        if label is None:
            return _deliver(good, bad, None)
        if label:
            bad |= 1 << i
        else:
            good |= 1 << i

    if not bad:
        return _deliver(good, bad, ("none", ()))
    rules, columns = _design(bad)
    active = (1 << len(rules)) - 1
    # Only this particular site may contribute additional multi-row evidence.
    for ticket, flags, violation in history:
        bots = _visible(ticket)
        if bots is None or len(bots) < 2:
            continue
        indices = tuple(_ID[flags[i]] for i in bots)
        if any(good >> i & 1 for i in indices):
            if violation:
                return None, lambda ticket, reading: None
            continue
        vote = sum(1 << j for j, r in enumerate(rules) if _accepts(r, indices))
        active &= ~vote if violation else vote
    for left in range(remaining, 0, -1):
        vote = _choose(active, columns, left)
        if vote is None:
            break
        label = ask(*_probe(columns[vote]))
        if label is None:
            break
        active &= ~vote if label else vote
    policy = rules[active.bit_length() - 1] if active.bit_count() == 1 else None
    return _deliver(good, bad, policy)
