"""An optimal interleaving and a controller. Lanes are numbered from zero."""
from itertools import product
from bench import emit, machine, route


def paths(job, p):
    return [route(group, p if i == len(job)-1 else 0)
            for i, group in enumerate(job)]


def forecast(job, p):
    """Loss under each control and the conjectured full recursion."""
    sizes = [len(a) + sum(a) for a in job]
    sizes[-1] += p
    total = sum(sizes)
    floor = int(total > 0 and not p)
    raw = shallow = floor
    for i, groups in enumerate(job):
        others = total - sizes[i]
        forced = others > 0 and (i == len(job)-1 or not p)
        raw = max(raw, len(groups)-others)
        shallow = max(shallow, len(groups)-others+forced)
    debt, remaining = 0, 0
    has_tail = False
    for i in reversed(sorted(range(len(job)), key=lambda j: -len(job[j]))):
        if i == len(job)-1 and p:
            has_tail = True
        debt = max(int(not has_tail and bool(remaining+sizes[i])),
                   len(job[i]) - (remaining-debt))
        remaining += sizes[i]
    return raw, shallow, debt


def weave(job, p, *, first_attempt=False):
    """Return a complete word with the fewest repeated visits.

    job is a nonempty sequence of lanes, each a sequence of group lengths >= 2.
    The last lane has p >= 0 terminal moves. An infeasible word is evidence,
    never a controller. Use compile_job for the guarded operation.
    """
    if not job or p < 0 or any(v < 2 for lane in job for v in lane):
        raise ValueError("invalid job")
    tail = len(job)-1
    # Build from the smallest lane outward. 'homes' includes time zero.
    word, homes, opened = [], [0], False
    for i in reversed(sorted(range(len(job)), key=lambda j: -len(job[j]))):
        groups = job[i]
        add_tail = p if i == tail else 0
        opened = opened or bool(add_tail)
        if not groups:
            word.extend([i] * add_tail)
            continue
        d = len(word)+1-len(homes)
        surplus = max(0, len(groups) - d - int(not opened))
        merged, zeros = [], [0]
        for length in groups[:surplus]:
            merged.extend([i] * (length+1))
            zeros.append(len(merged))

        # Cut inside all closed excursions if the new lane has the tail,
        # otherwise leaving the last excursion uncut is allowed.
        left = groups[surplus:]
        required = len(left) - int(not add_tail)
        cut = {z+1 for z in (homes[:-1] if add_tail else homes[:-2])}
        home_set = set(homes)
        for pos in range(1, len(word)):
            if len(cut) == required:
                break
            if pos not in home_set:
                cut.add(pos)
        assert len(cut) == required
        ends = sorted(cut)
        if not add_tail:
            ends.append(len(word))
        start = 0
        for length, stop in zip(left, ends, strict=True):
            merged.append(i)
            # Hold the projection at each bay crossing with a fresh slot.
            visits = [z for z in homes if start <= z <= stop]
            assert len(visits) <= 2
            if len(visits) == 2:
                # First build advanced while still AT the first home.
                # The new slot then saw BOTH homes. Preserve this failure.
                split = visits[0] + (0 if first_attempt else 1)
                merged.extend(word[start:split])
                merged.append(i)
                start = split
                length -= 1
            merged.extend(word[start:stop])
            merged.extend([i] * length)
            start = stop
        if add_tail:
            merged.extend([i] * add_tail)
            merged.extend(word[start:])
        if not opened:
            zeros.append(len(merged))
        word, homes = merged, zeros
    return word


def compile_job(job, p):
    """Empty slots -> (source, destination) or None to stop. Refuse any loss."""
    word = weave(job, p)
    loss = forecast(job, p)[-1]
    if loss:
        raise ValueError(f"at least {loss} repeated observations")
    return machine(paths(job, p), word)


def profile(job, p, word):
    routes = paths(job, p)
    idx = [0]*len(job)
    current = [0]*len(job)
    seen, collisions = {tuple(current): 0}, []
    for j, i in enumerate(word, 1):
        idx[i] += 1
        current[i] = routes[i][idx[i]]
        key = tuple(current)
        if key in seen:
            collisions.append([seen[key], j])
        else:
            seen[key] = j
    assert all(k+1 == len(r) for k, r in zip(idx, routes))
    return collisions


def jobs():
    for m in (3, 4):
        for count in range(5):
            for lens in product(range(count+1), repeat=m):
                if sum(lens) != count:
                    continue
                for spec in product((2, 3) if m == 3 else (2,), repeat=count):
                    job = [spec[sum(lens[:i]):sum(lens[:i+1])] for i in range(m)]
                    for p in range(3):
                        yield f"all{m}", job, p
    for j, h, shift, p in product((1, 2, 4), range(5, 13), range(3), range(3)):
        lengths = [1, j, h]
        yield "stress", [[2]*n for n in lengths[shift:] + lengths[:shift]], p
    for k in range(5):
        for b in range(k+1):
            for spec in product((2, 3), repeat=k):
                for p in range(1, 4):
                    yield "again", [spec[:b], spec[b:]], p


def run(first_attempt=False):
    for series, job, p in jobs():
        word = weave(job, p, first_attempt=first_attempt)
        collisions = profile(job, p, word)
        raw, shallow, prediction = forecast(job, p)
        if not collisions:
            machine(paths(job, p), word)
        yield dict(series=series, job=job, p=p, raw=raw, shallow=shallow,
                   prediction=prediction, word="".join(map(str, word)), repeat=collisions)


if __name__ == "__main__":
    import sys
    emit(run("--first" in sys.argv))
