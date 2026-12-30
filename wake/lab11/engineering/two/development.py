"""Build the candidate rules on three-name training sessions only."""

from collections import Counter
from itertools import combinations, permutations
import json

from learner import learn


def rhythms():
    for opens in combinations(range(6), 3):
        text = "".join("+" if i in opens else "-" for i in range(6))
        if all(2*text[:n].count("+") >= n for n in range(1, 7)):
            yield text


def live(schedule, sequence, side):
    queue, visible = [], []
    names = iter(sequence)
    for change in schedule:
        if change == "+":
            queue.append(next(names))
        else:
            queue.pop(side)
        visible.append(sorted(queue))
    return visible


def build():
    summaries, pooled, quiet = {}, [], []
    for tag, side in (("A", 0), ("B", -1)):
        examples = []
        counts = Counter()
        for cycle in rhythms():
            for order in permutations(("blue", "ochre", "red")):
                observed = live(cycle, order, side)
                one = learn([observed])
                overlaps = max(map(len, observed)) > 1
                counts["overlap" if overlaps else "single"] += 1
                counts["unique" if len(one) == 1 else "undecided" if one else "contradiction"] += 1
                if len(one) != (1 if overlaps else 2):
                    raise AssertionError("Unexpected candidate count")
                if not overlaps:
                    quiet.append(observed)
                examples.append(observed)
        pooled.extend(examples)
        summaries[tag] = dict(runs=len(examples), counts=counts, frozen=learn(examples))
    return dict(training=summaries, singleton_only=learn(quiet), mixed=learn(pooled))


if __name__ == "__main__":
    print(json.dumps(build(), indent=2, sort_keys=True))
