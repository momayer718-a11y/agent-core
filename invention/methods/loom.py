"""Search a monotone boundary. Binary block codes propose cuts, never proofs."""


def bits(s):
    while s:
        b = s & -s
        yield b
        s ^= b


def split(s, n):
    groups = [0] * n
    for i, b in enumerate(bits(s)):
        groups[i % n] |= b
    return groups


def maximal(f, edges, full):
    # Every omitted member must complete some known edge if restored.
    omitted = full ^ f
    essential = 0
    for edge in edges:
        missing = edge & omitted
        if missing.bit_count() == 1:
            essential |= missing
    return essential == omitted


def solve(items, ask):
    full = (1 << len(items)) - 1
    neg, pos = {0}, set()
    edges, frontier = [], {full} if full else set()

    def decode(s):
        return tuple(items[b.bit_length() - 1] for b in bits(s))

    def clear(s):
        return any(s & ~n == 0 for n in neg)

    def probe(batch):
        hits = []
        for s, hit in zip(batch, ask([decode(s) for s in batch])):
            if hit:
                hits.append(s)
                if not any(p & s == p for p in pos):
                    pos.difference_update([p for p in pos if p & s == s])
                    pos.add(s)
            else:
                neg.add(s)
                frontier.discard(s)
        return hits

    def grow(edge):
        trial = edges + [edge]
        for f in frontier:
            if f & edge != edge:
                yield f
            else:
                for b in bits(edge):
                    child = f ^ b
                    if child not in neg and maximal(child, trial, full):
                        yield child

    def refine(s, book):
        # Every conflict in s must hit each gap. Pack disjoint gaps first.
        gaps = sorted({s & ~n for n in neg}, key=lambda g: (g.bit_count(), g))
        rest, blocks = s, []
        for gap in gaps:
            if gap & ~rest == 0:
                rest ^= gap
                blocks.append(gap)
        if rest:
            yield s ^ rest
        for b in blocks:
            n = b.bit_count()
            if n == 1:
                continue
            if len(blocks) >= 5:
                drops = bits(b) if n <= 8 else split(b, 3)
            elif n > 20:
                if b == s and (
                    len(local) > 1 or edges and all(e.bit_count() == 1 for e in edges)
                ):
                    yield from split(b, 3)
                drops = split(b, 5)
            elif n <= 4:
                drops = bits(b)
            else:
                # Delete one binary column at a time. For a unique edge
                # with one member in b, its index is the negative pattern.
                cols = [
                    s ^ sum(x for j, x in enumerate(bits(b)) if j >> i & 1)
                    for i in range((n - 1).bit_length())
                ]
                book.append((b, cols))
                yield from cols
                continue
            for drop in drops:
                yield s ^ drop

    local, hint = [], full
    while frontier or pos:
        if not pos:
            hint = full
            remaining = sorted(frontier)
            # A small first batch avoids many redundant hits on a new edge.
            local = probe(remaining[:4])
            for i in range(4, len(remaining), 32):
                if pos:
                    break
                local = probe(remaining[i : i + 32])
            continue

        seed = min(pos, key=lambda p: (p.bit_count(), p))
        g = seed
        for p in local if seed in local else pos:
            g &= p
        if not clear(g & hint):
            g &= hint
        elif clear(g):
            g = seed

        # Query every unverified guess. A false guess leaves seed intact.
        batch = {g: None} if g != seed else {}
        book = []
        for sub in refine(g, book):
            if len(batch) == 32:
                break
            if not clear(sub):
                batch[sub] = None
        if not batch:
            for bit in bits(g):
                if not clear(g ^ bit):
                    batch[g ^ bit] = None
                    if len(batch) == 6:
                        break
        if not batch:
            # seed is positive and every single deletion has a negative witness.
            pos.remove(seed)
            frontier = set(grow(seed))
            edges.append(seed)
            continue

        if len(batch) == 1 and g in batch and all(g & p == g for p in pos):
            # Try likely final coverage checks while confirming g.
            for f in sorted(grow(g)):
                if not clear(f):
                    batch[f] = None
                    if len(batch) == 5:
                        break
        local = probe(batch)
        hint = full
        for b, cols in book:
            h = b
            for col in cols:
                if col in local:
                    h &= col
                elif clear(col):
                    h &= ~col
            if h.bit_count() == 1:
                hint &= ~(b ^ h)
    return list(map(decode, edges))
