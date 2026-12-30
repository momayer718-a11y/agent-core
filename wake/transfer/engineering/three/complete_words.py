"""Check the public function by running literal input words, without pruning pairs."""

from collections import Counter
from itertools import combinations, product
from pathlib import Path
from random import Random

from lookahead import diverge

KEYS = ("q10", "q2")


def oracle(model, states):
    # Refining equal output histories adds at least one class until stable.
    # A split in an n-state table must occur by length n-1.
    if len(states) == 1:
        return None
    for length in range(1, len(model)):
        for word in product(sorted(model[states[0]]), repeat=length):
            observed = set()
            for s in states:
                replies = []
                for u in word:
                    y, s = model[s][u]
                    replies.append(y)
                observed.add(tuple(replies))
            if len(observed) > 1:
                return list(word)
    return None


def check(total, family, model, choices):
    for states in choices:
        expected = oracle(model, states)
        actual = diverge(model, states)
        if actual != expected:
            raise ValueError(model, states, expected, actual)
        total[family, len(model), len(states), len(actual) if actual else 0] += 1


def records():
    total = Counter()
    names = ("b", "a", "Z")
    choices = [list(s) for k in range(1, 4) for s in combinations(names, k)]
    for arcs in product(tuple(product(("one", "zero"), names)), repeat=6):
        model = {s: {q: list(arcs[2*i+j]) for j, q in enumerate(reversed(KEYS))}
                 for i, s in enumerate(names)}
        check(total, "all", model, choices)
    if sum(total.values()) != 326592:
        raise ValueError("incomplete small table grid")
    rng = Random(617)
    for n in (4, 5, 6, 7, 8):
        for t in range(256):
            names = list(map(str, range(n)))
            rng.shuffle(names)
            # Include rare signals, equivalent states, and dense responses.
            model = {}
            for s in names:
                model[s] = {}
                for q in reversed(KEYS):
                    marker = (s == names[-1] and q == "q10") if t % 3 == 0 else rng.randrange(2 + t % 5) == 0
                    model[s][q] = ["x" if marker else "y", rng.choice(names)]
            check(total, "larger", model, [names[:2], names[-2:], names[1:4], names])
    return "family,states,candidates,word_length_or_zero,cases\n" + "".join(
        ",".join(map(str, (*key, count))) + "\n" for key, count in sorted(total.items()))


if __name__ == "__main__":
    Path("words.csv").write_text(records(), encoding="utf-8")
