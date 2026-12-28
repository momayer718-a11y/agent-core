"""Learn a monotone Boolean boundary using speculative intersections."""


def _bits(mask):
    while mask:
        bit = mask & -mask
        yield bit
        mask ^= bit


def _split(mask, fanout):
    bits = list(_bits(mask))
    width = (len(bits) + fanout - 1) // fanout
    for i in range(0, len(bits), width):
        yield sum(bits[i : i + width])


def _maximal(mask, edges, universe):
    # Each missing item must complete an edge if put back.
    missing = universe ^ mask
    essential = 0
    for edge in edges:
        blocked = edge & missing
        if blocked.bit_count() == 1:
            essential |= blocked
    return essential == missing


def solve(items, ask):
    return _run(items, ask, 3, True)


def _run(items, ask, fanout, merge):
    full = (1 << len(items)) - 1

    def group(mask):
        return tuple(items[b.bit_length() - 1] for b in _bits(mask))

    # Upper boundary of the sets that avoid every certified conflict.
    frontier = {full} if full else set()
    edges = []
    pending = set()
    negatives = {0}

    def clear(mask):
        return any(mask & ~n == 0 for n in negatives)

    def probe(masks):
        results = ask([group(m) for m in masks])
        for mask, hit in zip(masks, results):
            if hit:
                pending.difference_update([p for p in pending if p & mask == mask])
                pending.add(mask)
            else:
                negatives.add(mask)
                frontier.discard(mask)
        return results

    def cuts(s, block):
        # If the rest is clear, every conflict inside s needs a member
        # of block. Refine this constraint until a probe can teach us more.
        rest = s ^ block
        if not clear(rest):
            yield rest
        elif block.bit_count() > 1:
            for part in _split(block, fanout):
                yield from cuts(s, part)

    while frontier or pending:
        if not pending:
            # A maximal set avoiding all edges can only be covered by
            # a past negative if they are equal.
            ordered = sorted(frontier)
            for i in range(0, len(ordered), 32):
                probe(ordered[i : i + 32])
                if pending:
                    break
            continue
        s = min(pending, key=lambda m: (m.bit_count(), m))
        masks = []
        for cut in cuts(s, s):
            masks.append(cut)
            if len(masks) == 32:
                break
        if masks:
            results = probe(masks)
            # A unique conflict survives the intersection of all hits.
            # The hypothesis is expendable; never assume it was true.
            if merge and sum(results) > 1:
                meet = s
                for mask, hit in zip(masks, results):
                    if hit:
                        meet &= mask
                if not clear(meet) and not any(p & meet == p for p in pending):
                    probe([meet])
            continue
        # All single deletions are certified clear.
        pending.remove(s)
        edges.append(s)
        new = set()
        for f in frontier:
            if f & s != s:
                new.add(f)
            else:
                for b in _bits(s):
                    child = f ^ b
                    if child not in negatives and _maximal(child, edges, full):
                        new.add(child)
        frontier = new
    return [group(mask) for mask in edges]
