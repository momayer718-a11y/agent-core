"""Post-hoc only. Fit the best finite mask decoder within each mechanism."""
from collections import Counter, defaultdict
from itertools import combinations

RELAY = "RPUD"
EMPTY_USES = "DXCJ"
RULES = ("stable", "transfer", "guarded", "first", "path")
SUBSETS = tuple(ix for n in (1, 2, 3) for ix in combinations(range(3), n))


def answers_for(r):
    return [(r+i) % 4 for i in (1, 2, 3)]


def features(host):
    damage = [a["removed"] for a in host["actions"]]
    for ix in SUBSETS:
        yield "".join(str(i+1) for i in ix), tuple(tuple(damage[i]) for i in ix)
    yield "remaining", tuple(4-len(m) for m in damage)
    for field in ("shuffled", "sham"):
        yield field, tuple(tuple(m) for m in host[field])
    yield "hidden", ()


def capacity(rows):
    bins = defaultdict(lambda: defaultdict(Counter))
    for row in rows:
        for name, observation in features(row["host"]):
            bins[name][observation][row["params"][0]] += 1
    return {name: dict(best=sum(max(c.values()) for c in groups.values()),
                       patterns=len(groups), unique=sum(sum(c.values()) for c in groups.values() if len(c) == 1))
            for name, groups in bins.items()}


def by_mechanism(rows):
    counts = {k: dict(hits=[0]*3, all_three=0, donor_three=0) for k in rows[0]["answers"]}
    budget = Counter(dict(initial=0, writes=0, toggles=0, used=0, probes=0))
    for row in rows:
        r = row["params"][0]
        for k, y in row["answers"].items():
            ok = [int(x == t) for x, t in zip(y, answers_for(r), strict=True)]
            c = counts[k]
            c["all_three"] += int(all(ok))
            c["hits"] = [x+y for x, y in zip(c["hits"], ok, strict=True)]
            c["donor_three"] += int(y == answers_for(r+1))
        h = row["host"]
        budget["initial"] += h["stock"]
        budget["probes"] += sum(len(v) for v in h["probes"].values())
        for action in h["actions"]:
            budget["writes"] += len(action["written"])
            budget["used"] += len(action["used"])
            budget["toggles"] += action["toggled"]
    return dict(n=len(rows), panels=counts, budget=dict(budget), capacity=capacity(rows))


def confusion(rows, guess, truth):
    c = dict(tp=0, fp=0, fn=0, tn=0)
    for row in rows:
        y, p = truth(row), guess(row)
        assert type(y) is type(p) is bool
        c[("t" if p == y else "f") + ("p" if p else "n")] += 1
    return c


def aggregate(rows):
    parts = defaultdict(list)
    for row in rows:
        parts[row["mechanism"]].append(row)
    measured = {k: by_mechanism(part) for k, part in parts.items()}
    truth = lambda row: row["mechanism"] in RELAY
    scores = {name: confusion(rows, lambda row: row["observer"][name], truth) for name in RULES}
    perfect = confusion(rows, lambda row: row["answers"]["base"] == answers_for(row["params"][0]), truth)
    sensitive = lambda row: row["observer"]["mask_sensitive"]
    ability = lambda row: measured[row["mechanism"]]["capacity"]["123"]["unique"] == measured[row["mechanism"]]["n"]
    return dict(n=len(rows), relays=sum(map(truth, rows)), relay_tests=scores, score_only=perfect,
                mask_capability=confusion(rows, sensitive, ability),
                mask_behavior=confusion(rows, sensitive, lambda row: row["mechanism"] in EMPTY_USES),
                mechanisms=measured)
