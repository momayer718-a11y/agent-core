"""A deliberately direct, quadratic reference for small trace sets."""

from itertools import combinations, combinations_with_replacement, product


def reference(rows):
    """Build each candidate independently from sets of row positions."""
    reads = [frozenset(row["reads"]) for row in rows]
    outputs = [frozenset(row["changed"]) for row in rows]
    by_resource = {r: {i for i, names in enumerate(reads) if r in names}
                   for r in sorted(set().union(*reads))}
    by_item = {y: {i for i, items in enumerate(outputs) if y in items}
               for y in sorted(set().union(*outputs))}
    result = []
    for resource, present in by_resource.items():
        for item, changed in by_item.items():
            overlap = present & changed
            if not overlap:
                continue
            stats = dict(rise=0, fall=0, mixed=0, flat=0)
            for left, right in combinations(set(reads), 2):
                if (left ^ right) != {resource}:
                    continue
                if resource in left:
                    left, right = right, left
                low = {i in changed for i, names in enumerate(reads) if names == left}
                high = {i in changed for i, names in enumerate(reads) if names == right}
                if len(low) > 1 or len(high) > 1:
                    stats["mixed"] += 1
                elif low == high:
                    stats["flat"] += 1
                elif True in low:
                    stats["fall"] += 1
                else:
                    stats["rise"] += 1
            result.append(dict(resource=resource, item=item, support=len(overlap),
                               read_only=len(present - changed), change_only=len(changed - present),
                               neither=len(rows) - len(changed | present),
                               twins=sum(1 for v in by_resource.values() if v == present) - 1,
                               **stats))
    return result


def subsets(names):
    return [list(group) for size in range(len(names) + 1) for group in combinations(names, size)]


def compare(suggest, cases):
    total = 0
    for records in cases:
        rows = [dict(run=str(n), reads=rs, changed=ys) for n, (rs, ys) in enumerate(records)]
        expected = reference(rows)
        actual = suggest(rows)
        if actual != expected:
            raise ValueError(("reference mismatch", rows, expected, actual))
        total += 1
    return total


def check(suggest):
    kinds = list(product(subsets("ABC"), subsets("y")))
    exhaustive = (batch for count in range(len(kinds) + 1) for batch in combinations(kinds, count))
    first = compare(suggest, exhaustive)
    more = list(product(subsets("AB"), subsets("xy")))
    second = compare(suggest, combinations_with_replacement(more, 4))
    if (first, second) != (65536, 3876):
        raise ValueError("incomplete enumeration")
    print("independent trace checks", first, second, flush=True)


if __name__ == "__main__":
    from signals import suggest

    check(suggest)
