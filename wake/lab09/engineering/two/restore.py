"""Delayed historical cells needed to decide whether any online copy could be read."""

from collections import Counter, defaultdict
from functools import lru_cache

import learner
from study import pretty, tab
from worlds import layout, omissions


def shape(mask):
    return mask.bit_count(), tuple(i for i in range(mask.bit_length()) if mask >> i & 1)


def remove_supersets(differences):
    keep = []
    for mask in sorted(set(differences), key=shape):
        if not mask:
            raise ValueError("historical cells cannot separate opposite answers")
        if not any(q & mask == q for q in keep):
            keep.append(mask)
    return tuple(keep)


@lru_cache(maxsize=32768)
def hit(constraints):
    """Any solution must include one of the positions in the smallest difference."""
    if not constraints:
        return 0
    options = []
    remaining = constraints[0]
    while remaining:
        bit = remaining & -remaining
        remaining -= bit
        options.append(bit | hit(tuple(d for d in constraints if not d & bit)))
    return min(options, key=shape)


def best(bad, good, allowed):
    return hit(remove_supersets((x ^ y) & allowed for x in bad for y in good))


def example(key, bad, good, local, other):
    missing, visible, query, f = key
    return {"missing": missing, "visible": visible, "request": list(query), "failed": f,
            "offline": sorted(bad), "online": sorted(good),
            "local": local, "unrestricted": other}


def outputs(n):
    s = n-1
    jobs, queries = layout(n)
    pairs = learner.future_pairs(s, jobs)
    coefficients = learner.chain_masks(s, jobs)
    columns = [pairs.index(tuple(sorted(query))) for query in queries]
    paths = [sum(((1 << s)-1) << (s*i) for i in range(s) if coefficients[j] >> i & 1)
             for j in columns]
    models = learner.possible_codes(s, jobs)
    records, distribution, results = [], Counter(), {}
    samples = {"first": None, "improvement": None, "outside_one": None, "hardest": None}
    highest = -1
    for m, group in sorted(omissions(n), key=lambda pair: (pair[0].bit_count(), pair[0])):
        same = defaultdict(list)
        for full, future in models:
            same[full & ~m].append((full, future))
        on = off = ambiguous = local_cost = unrestricted_cost = saved = outside = 0
        for v, compatible in sorted(same.items()):
            for j, query in enumerate(queries):
                idx = columns[j]
                for f in range(s):
                    bad = [x for x, choices in compatible if choices[idx] == 1 << f]
                    if not bad:
                        on += 1
                        continue
                    if len(bad) == len(compatible):
                        off += 1
                        continue
                    good = [x for x, choices in compatible if choices[idx] != 1 << f]
                    ambiguous += 1
                    original = best(bad, good, m & paths[j])
                    free = best(bad, good, m)
                    a, b = original.bit_count(), free.bit_count()
                    assert 0 < b <= a
                    local_cost += a
                    unrestricted_cost += b
                    saved += int(a != b)
                    outside += int(bool(free & ~paths[j]))
                    distribution[group, a, b] += 1
                    key = m, v, query, f
                    results[key] = original, free
                    for label, keep in (("first", True), ("improvement", a > b),
                                        ("outside_one", a > b and b == 1)):
                        if keep and samples[label] is None:
                            samples[label] = example(key, bad, good, original, free)
                    if b > highest:
                        highest = b
                        samples["hardest"] = example(key, bad, good, original, free)
        trials = len(same)*len(queries)*s
        assert trials == on+off+ambiguous
        records.append((m, group, len(same), trials, on, off, ambiguous, local_cost,
                        unrestricted_cost, saved, outside))
    tables = {
        f"restore{n}.csv": tab("missing loss histories trials online offline ambiguous local_cost "
                               "unrestricted_cost improved uses_outside", records),
        f"prices{n}.csv": tab("loss local unrestricted cases",
                              ((*k, v) for k, v in sorted(distribution.items()))),
        f"restore{n}.json": pretty(samples),
    }
    return tables, results
