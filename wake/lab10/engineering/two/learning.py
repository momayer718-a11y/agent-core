"""Fit only on panel keys, input words and observed returns from development."""

from collections import Counter, defaultdict
from itertools import product
import json
import sys

from predict import tokens


def workloads(word):
    return word.count("A") + word.count("X"), word.count("B") + word.count("X")


def subgroups(words):
    """Control both sample size and the joint distribution of volume per source."""
    pools = defaultdict(list)
    for w in words:
        pools[workloads(w)].append(w)
    quiet = {w for w in words if "X" not in w}
    target = Counter(map(workloads, quiet))
    matched = set()
    for key, size in target.items():
        ranked = sorted(pools[key], key=lambda w: (-w.count("X"), w))
        matched.update(ranked[:size])
    if len(quiet) != 180 or Counter(map(workloads, matched)) != target:
        raise ValueError("unbalanced training subsets")
    return {"work": set(words), "quiet": quiet, "matched": matched}


def lookup(samples, width):
    counts = defaultdict(lambda: [0, 0])
    for word, bits in samples:
        for end, flag in enumerate(bits, start=1):
            counts[word[max(0, end - width):end]][int(flag)] += 1
    return dict(counts)


def fit(samples, subset, panel, name):
    retained = {}
    evidence = []
    for code in product(("F", "L"), ("AB", "BA"), ("0", "1")):
        recipe = "".join(code)
        counts = {s: [0, 0] for s in ".AB"}
        for word, bits in samples:
            if word in subset:
                for s, v in zip(tokens(word, recipe), bits, strict=True):
                    counts[s][int(v)] += 1
        clean = not any(zero and one for zero, one in counts.values())
        if clean:
            retained[recipe] = {s: str(int(one > 0)) for s, (zero, one) in counts.items()
                                if zero or one}
        evidence.append(dict(panel=panel, sample=name, words=len(subset), recipe=recipe,
                             idle0=counts["."][0], idle1=counts["."][1],
                             a0=counts["A"][0], a1=counts["A"][1],
                             b0=counts["B"][0], b1=counts["B"][1], kept=int(clean)))
    return retained, evidence


def learn(observations):
    episodes = defaultdict(list)
    for panel, word, bits in observations:
        episodes[panel].append((word, bits))
    rules = {}
    evidence = []
    words = sorted(w for w, _ in next(iter(episodes.values())))
    sets = subgroups(words)
    if len(episodes) != 8 or len(set(words)) != 961:
        raise ValueError("incomplete training")
    for panel, records in sorted(episodes.items()):
        if sorted(w for w, _ in records) != words:
            raise ValueError("training orders do not match")
        rule = {"current": lookup(records, 1), "recent": lookup(records, 3)}
        for name, subset in sets.items():
            rule[name], detail = fit(records, subset, panel, name)
            evidence.extend(detail)
        rules[panel] = rule
    schedule = [dict(word=w, a=workloads(w)[0], b=workloads(w)[1],
                     quiet=int(w in sets["quiet"]), matched=int(w in sets["matched"])) for w in words]
    return rules, schedule, evidence


if __name__ == "__main__":
    json.dump(learn(json.load(sys.stdin)), sys.stdout)
