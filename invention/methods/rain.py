def _bits(xs):
    while xs:
        b = xs & -xs
        yield b
        xs ^= b


def _frontier(universe, edges):
    # Remove a minimal hitting set of the known edges. The first removed
    # member in each branch is unique. Each removal needs a private edge.
    stack = [(universe, 0)]
    while stack:
        s, fixed = stack.pop()
        lost = universe ^ s
        witnesses = 0
        unhit = 0
        for e in edges:
            hit = e & lost
            if not hit:
                if not unhit:
                    unhit = e
            elif not (hit & (hit - 1)):
                witnesses |= hit
        if witnesses != lost:
            continue
        if not unhit:
            yield s
        else:
            for b in _bits(unhit & ~fixed):
                stack.append((s ^ b, fixed))
                fixed |= b


def solve(items, ask):
    universe = (1 << len(items)) - 1
    if not universe:
        return []

    def decode(s):
        return tuple(items[b.bit_length() - 1] for b in _bits(s))

    state = 3211

    def shuffle(seq):
        nonlocal state
        for i in range(len(seq) - 1, 0, -1):
            state = (1664525 * state + 1013904223) & 0xFFFFFFFF
            j = (state * (i + 1)) >> 32
            seq[i], seq[j] = seq[j], seq[i]

    yes, no, solved = set(), {0}, []

    def safe(s):
        return any((s & n) == s for n in no)

    def must(s):
        mandatory = 0
        for n in no:
            d = s & ~n
            if d & (d - 1) == 0:
                mandatory |= d
        return mandatory

    def check(masks):
        return ask([decode(q) for q in masks])

    batch = {}

    def add(s):
        if (
            len(batch) < 32
            and s not in batch
            and not safe(s)
            and not any(e & s == e for e in yes)
            and not any(e & s == e for e in solved)
        ):
            batch[s] = None

    if len(items) <= 5:
        batch = dict.fromkeys(range(1, universe + 1))
    else:
        add(universe)
        for i in range(31):
            bits = list(_bits(universe))
            shuffle(bits)
            size = max(1, len(items) * (17 + i % 8 * 9) // 100)
            add(sum(bits[:size]))

    frontier = None
    while True:
        for s, answer in zip(batch, check(batch)):
            if answer:
                frontier = None
                if not any(s & p == p for p in yes):
                    yes = {p for p in yes if p & s != s}
                    yes.add(s)
            else:
                no.add(s)
        batch = {}
        seeds = []
        for s in sorted(yes, key=lambda s: (s.bit_count(), s)):
            m = must(s)
            if m == s:
                solved.append(s)
            else:
                seeds.append((s, m))
        yes.difference_update(solved)
        if not seeds:
            # Stream maximal subsets avoiding the certified edges.
            # At this boundary, an old negative can cover s only by equality.
            if frontier is None:
                frontier = _frontier(universe, solved)
            for s in frontier:
                if s not in no:
                    batch[s] = None
                    if len(batch) == 32:
                        break
            if not batch:
                return [decode(s) for s in solved]
            continue
        # Try small variations of the mandatory part shared by the seeds.
        s, m = seeds[0]
        singles = universe ^ m
        for n in no:
            if n & m == m:
                singles &= ~n
        if singles and singles.bit_count() <= 25:
            for b in _bits(singles):
                add(m | b)

        # Intersect compatible positives and seek a proof in the same batch.
        guesses = []
        for s, m in seeds:
            if any(c & s == c for c in guesses):
                continue
            c = s
            for q, _ in seeds:
                if c & q != c and not safe(c & q):
                    c &= q
            guesses.append(c)
            add(c)
            if len(guesses) >= 8:
                break
        if all(c.bit_count() <= 8 for c in guesses):
            for i, s in enumerate(_frontier(universe, solved + guesses)):
                if i >= 16:
                    break
                add(s)
        for c in guesses:
            if c.bit_count() <= 10:
                for b in _bits(c):
                    if len(batch) >= 23:
                        break
                    add(c ^ b)
        if batch and all(must(c) == c for c in guesses):
            continue
        chosen = []
        for s, m in seeds:
            if all(safe(s & q) for q, _ in chosen):
                chosen.append((s, m))
                if len(chosen) >= 8:
                    break
        # Make definite progress even when every guess is wrong.
        s, m = chosen[0]
        add(s ^ next(_bits(s ^ m)))
        for i, (s, m) in enumerate(chosen):
            stop = len(batch) + (32 - len(batch)) // (len(chosen) - i)
            bits = list(_bits(s ^ m))
            shuffle(bits)
            if len(bits) <= min(8, stop - len(batch)):
                for b in bits:
                    add(s ^ b)
            for _ in range(8):
                if len(batch) >= stop:
                    break
                shuffle(bits)
                k = min(6, max(2, len(bits) // 2))
                for j in range(k):
                    t = sum(bits[j::k])
                    add(m | t if singles.bit_count() > 25 else s ^ t)
                    if len(batch) >= stop:
                        break
            for b in bits:
                if len(batch) >= stop:
                    break
                add(s ^ b)
