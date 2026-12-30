"""Check the passive limits by enumerating compatible parameters, then replay every decision."""

from collections import Counter, defaultdict
from functools import lru_cache
from itertools import product
import json

from holdaudit import HERE, rows, require, words, score


ARMS = ("now", "keep", "stop", "natural", "thermal", "B", "Bhide", "Bswap", "Btrigger",
        "C", "Chide", "Cswap", "Ctrigger")


def costs(h, b, r, e, w):
    gap = w-e-b
    if gap == 0:
        return (9+w, 6)
    warm = int(abs(gap) <= h) * (1+r*int(abs(gap) == 1))
    if gap < 0:
        return (4+w, 4-warm)
    return (4+w-warm, 4)


def kept_label(h, b, r, e):
    return costs(h, b, r, e, 3)[0]-3


@lru_cache(maxsize=12000)
def inverse(r, u, initial, current, word, steady):
    # Focal observation of job three and any later ordinary/early services.
    # No information about the other port's arrivals is included.
    if steady and initial != current[0]:
        return -1, -1
    candidates = [(a, c, b) for a in range(3) for c in range(3) for b in (0, 1)
                  if (not steady or a == c) and kept_label(a, 0, r, u) == kept_label(initial, 0, r, u)]
    location = 0
    for j, early in enumerate(map(int, word), 6):
        value = kept_label(*current, r, early)
        candidates = [(a, c, b) for a, c, b in candidates if kept_label(c, b, r, early) == value]
        if not location and {t[2] for t in candidates} == {1}:
            location = j
    require((initial, *current) in candidates, "eliminated own world")
    return location, len(candidates)


def replay(r, prior, old, h, b, word, arm, edit):
    # All cases share an ordinary cold start and a simultaneous next job.
    # The other device never pays more than 6 directly, below its trigger.
    leads = [0, 0, prior, 0, 0, *map(int, word)]
    focal, peer = [4, 9], [4, 6]
    weights, fees = [0, 0], [4, 9]
    for i in range(2, 11):
        if arm == "now":
            w = 0
        elif arm == "stop":
            w = 3 if i < 5 else 0
        elif arm in ("keep", "thermal", "natural") or i <= 3:
            w = 3
        else:
            last = fees[-1]
            if last is None:
                w = weights[-1]
            elif not weights[-1]:
                w = 3 if last > 7 else 0
            elif arm[0] == "B":
                seen = {(leads[j], fees[j]) for j in range(2, i-1) if weights[j]}
                w = 0 if (leads[i-1], 4) in seen and last < 4 else 3
            else:
                w = 0 if last < 4-leads[i-1] else 3
        mode = (old, 0) if i < 5 else (h, b)
        a, other = costs(*mode, r, leads[i], w)
        focal.append(a)
        peer.append(other)
        weights.append(w)
        observation = a-w
        if edit == i+1:
            observation = (costs(h, 1-b, r, leads[i], w)[0]-w if arm.endswith("swap") else None)
        fees.append(observation)
    mask = "".join("1" if x else "0" for x in reversed(weights))
    actual = [x-y for x, y in zip(focal, weights)]
    first = next((i+1 for i in range(5, 11) if weights[2] and not weights[i]), 0)
    return format(int(mask, 2), "x"), {"elapsed": [focal, peer]}, first, "".join(map(str, actual))


def counter(tally, shift, permitted, stop, prices):
    tally["n"] += 1
    tally["stop"] += int(bool(stop))
    tally["false_stop"] += int(shift == 0 and stop > 0)
    tally["no_stop"] += int(shift == 1 and not stop)
    for key in ("joint", "harm", "clean", "save0", "save1", "lost", "saved",
                "peak0", "peak1", "late0", "late1"):
        tally[key] += prices[key]
    tally["gain"] += int(prices["gain"] > 0)
    cert = permitted in range(1, 11)
    tally["certified"] += int(cert)
    tally["terminal"] += int(permitted == 11)
    tally["early_act"] += int(stop > 0 and (not cert or stop <= permitted))
    tally["missed_date"] += int(cert and (not stop or stop-1 > permitted))


def verify_options(data):
    keys = set(product(("aliased", "absent"), (0, 1), (0, 1), range(4)))
    for example in data:
        name, r, e, w = [example[k] for k in ("pair", "slope", "early", "wait")]
        keys.remove((name, r, e, w))
        heat = [2, 1] if name == "aliased" else [0, 0]
        pair = []
        for b in range(2):
            pair.append(dict(world=[heat[b], b], trial=list(costs(heat[b], b, r, e, w)),
                             keep=list(costs(heat[b], b, r, e, 3))))
        safe = not any(max(t-k for t, k in zip(x["trial"], x["keep"])) > 0 for x in pair)
        clue = pair[0]["trial"][0] != pair[1]["trial"][0]
        require(pair == example["prices"] and safe == example["safe"] and clue == example["clue"],
                "choice evidence")
    require(not keys, "missing action pairs")


def verify():
    live = set(product(range(2), range(2), range(3), range(3), range(2), range(2), words()))
    aggregates = defaultdict(Counter)
    for row in rows("classes.csv"):
        r, u, a, h, b, d = [int(row.pop(k)) for k in "slope prior old heat shift focus".split()]
        word = row.pop("word")
        live.remove((r, u, a, h, b, d, word))
        front = {"free": inverse(r, u, a, (h, b), word, False),
                 "fixed": inverse(r, u, a, (h, b), word, True)}
        require((*front["free"], *front["fixed"]) ==
                tuple(int(row.pop(k)) for k in "free count fixed stable_count".split()), "frontier")
        _, held, _, service = replay(r, u, a, h, b, word, "keep", 0)
        require(row.pop("service") == service, "retained history")
        starts = {}
        for name in ARMS:
            at = 0
            if name.endswith(("hide", "swap")):
                at = 6+word.index("1") if "1" in word else 0
            if name.endswith("trigger") and starts[name[0]]:
                at = starts[name[0]]-1
            bits, actual, first, _ = replay(r, u, a, h, b, word, name, at)
            require(bits == row.pop(name+"_x") and row.pop(name+"_y") == "0",
                    ("arm", r, u, a, h, b, d, word, name))
            starts[name] = first
            compare = held
            if name == "thermal":
                compare = replay(0, u, a, h, b, word, "keep", 0)[1]
            if name == "natural":
                compare = replay(r, u, a, h, b, "000000", "keep", 0)[1]
            quantities = score(actual, compare)
            for family, (decision, _) in front.items():
                if decision != -1:
                    counter(aggregates[f"{r}_{family}_{name}"], b, decision, first, quantities)
        require(not row, "unexpected columns")
    result = json.loads((HERE/"limits.json").read_text())
    require(not live, "missing setups")
    require(dict(aggregates) == result["totals"], "third study summaries")
    verify_options(result["options"])
    print("Independent history classes, price comparisons and safe actions agree.")


if __name__ == "__main__":
    verify()
