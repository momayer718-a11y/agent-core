"""Small exhaustive oracles, independent of the implementation's scanning logic."""

from collections import Counter
from itertools import product
import json

from firstfork import diff, locate


def outcome(values):
    # All completions have the same earliest difference iff both extremes do.
    low = [i for i, x in enumerate(values) if x is not True]
    known = [i for i, x in enumerate(values) if x is False]
    holes = [i for i, x in enumerate(values) if x is None]
    first = min(known, default=None)
    if min(low, default=None) != first:
        state = "unknown"
    else:
        state = "same" if first is None else "different"
    return dict(state=state, gap=min(holes, default=None), first=first)


def check():
    values = Counter()
    for n in range(10):
        for seq in product((True, False, None), repeat=n):
            expected = outcome(seq)
            if locate(list(seq)) != expected:
                raise ValueError(("locate", seq))
            values[expected["state"]] += 1

    domain = (None, 0, (1 << 63)-1)
    pairs = []
    for size in range(3):
        rows = list(map(list, product(domain, repeat=size)))
        for a, b in product(rows, repeat=2):
            columns = [j for j in range(size) if a[j] != b[j]]
            pairs.append((a, b, columns))
    tables = Counter()
    for n in range(4):
        for example in product(pairs, repeat=n):
            cells = [(i, j) for i, (_, _, js) in enumerate(example) for j in js]
            want = list(min(cells)) if cells else None
            got = diff([a for a, _, _ in example], [b for _, b, _ in example])
            if got != want:
                raise ValueError(("diff", example, want, got))
            tables["equal" if not cells else "row"+str(want[0])] += 1
    if sum(values.values()) != 29524 or sum(tables.values()) != 761944:
        raise ValueError("denominator")
    return dict(sequences=dict(values), tables=dict(tables))


if __name__ == "__main__":
    print(json.dumps(check(), sort_keys=True, indent=2))
