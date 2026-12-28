"""Supplementary finite checks of the normalized bounded rule, not scored scenes."""
from collections import Counter
from itertools import product
import json

from judge import assess


def checks():
    complete = list(product((0, 1, 2), repeat=4))
    # Reference semantics: set of all ways to fill only the missing slots.
    def fill(pattern):
        return set(product(*[(0, 1, 2) if x is None else (x,) for x in pattern]))

    def sparse(pattern):
        return {i: value for i, value in enumerate(pattern, 1) if value is not None}

    def fact(x):
        n = x.count(0)
        if n == 4:
            return "zero"
        if n < 3:
            return "repeat"
        return "mismatch" if 2 in x else "once"

    def compare(observed, histories):
        options = sorted({facts[x] for x in histories})
        got = assess("full", "bounded", observed)
        assert got["worlds"] == len(histories) and got["possible"] == options
        if len(options) == 1:
            assert got["reason"] == options[0] and got["basis"] == "conditional"
            assert got["decision"] == ("use" if options == ["once"] else "deny")
        else:
            assert got["decision"] == "unknown" and got["reason"] == "ambiguous"
        return got["reason"]

    facts = {x: fact(x) for x in complete}
    partial = [(sparse(x), fill(x)) for x in product((None, 0, 1, 2), repeat=4)]
    different, same, triple = Counter(), Counter(), Counter()
    for (a, ha), (b, hb) in product(partial, repeat=2):
        # At least one of two distinct roots describes the true slots.
        different[compare([("A", a), ("I", b)], ha | hb)] += 1
    for a, _ in partial:
        same[compare([("A", a), ("T", a)], complete)] += 1
    for truth in complete:
        data = sparse(truth)
        sources = "AIJ"
        triple[compare([(ch, data) for ch in sources], [truth])] += 1
        for other in complete:
            if truth == other:
                continue
            for faulty in sources:
                views = [(ch, sparse(other) if ch == faulty else data) for ch in sources]
                triple[compare(views, [truth])] += 1
    assert different.total() == 4**8 and same == {"ambiguous": 4**4}
    assert triple.total() == 81*(1+3*80)
    return dict(two_roots=different, same_root=same, complete_triples=triple)


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Enable assertions")
    print(json.dumps(checks(), indent=2))
