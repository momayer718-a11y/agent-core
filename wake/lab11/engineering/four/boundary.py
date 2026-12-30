"""Paired and exhaustive challenges to the frozen dispatch evidence."""

from collections import Counter
from itertools import combinations, permutations, product
import json
import sys

from experiment import HERE, Peer, blank, cohort, measure, require, run_case
from plant import KINDS, LABELS, profiles

METHODS = ("point", "folded", "checked", "fill", "latest", "busy", "public")
SIZES = {"other": 1728, "both": 1728, "either": 1728, "extra": 6912,
         "dock": 13824, "delay": 13824, "missing": 13824, "two_missing": 20736}


def cases(mode):
    for a, b in product(profiles(4), repeat=2):
        if mode in ("other", "both", "either"):
            yield a, b, mode, {}
            continue
        for owner in LABELS:
            if mode == "extra":
                for name in LABELS:
                    yield a, b, owner, dict(extra=name)
            elif mode == "two_missing":
                for absent in combinations(range(4), 2):
                    yield a, b, owner, dict(lost=absent)
            else:
                for q in range(4):
                    if mode == "dock":
                        yield a, b, owner, dict(dock=((q, 4),))
                    elif mode == "delay":
                        yield a, b, owner, dict(delayed=(q, 30))
                    elif mode == "missing":
                        yield a, b, owner, dict(lost=(q,))
                    else:
                        raise ValueError("Unknown control")


def special_dock(a, b):
    return tuple((q, 3+a[q]) for q in range(4) if a[q] != b[q])


def handoff(log):
    return [r for r in log if r["at"] <= 24]


def paired(kind, old, peers):
    counts = Counter()
    scores = {key: {name: blank() for name in METHODS} for key in ("ordinary", "shifted")}
    for a, b in product(profiles(4), repeat=2):
        if sum(x != y for x, y in zip(a, b)) != 2:
            continue
        for pressure, order in product((False, True), permutations(range(4))):
            base, first = run_case(kind, old, a, b, "A", pressure, order, METHODS, *peers, log=True)
            swap, second = run_case(kind, old, a, b, "B", pressure, order, METHODS, *peers,
                                    dock=special_dock(a, b), log=True)
            require(handoff(first) == handoff(second), "different handoff")
            require(base["methods"] == swap["methods"], "different decision")
            require((base["target"], swap["target"]) == ("A", "B"), "outlet check")
            counts["pairs"] += 1
            counts["same_visible"] += 1
            counts["opposite_effect"] += 1
            counts["clean_pair"] += int(base["first"] is None and swap["first"] is None)
            counts["different_T"] += int(base["first"] != swap["first"])
            for key, outcome in (("ordinary", base), ("shifted", swap)):
                for method in METHODS:
                    measure(scores[key][method], method, outcome, order)
    require(counts["pairs"] == 1152, "paired denominator")
    return dict(counts=counts, scores=scores)


def examples(kind, old, peers):
    a, b = (1, 1, 0, 0), (1, 0, 1, 0)
    order = (1, 2, 3, 0)
    for tag, owner, settings in (
        ("ordinary", "A", {}),
        ("shifted", "B", dict(dock=special_dock(a, b))),
        ("common", "other", {}),
        ("late", "A", dict(delayed=(1, 30))),
        ("gap", "B", dict(lost=(1,))),
    ):
        result, notes = run_case(kind, old, a, b, owner, True, order, METHODS, *peers,
                                 log=True, **settings)
        for row in notes:
            yield dict(kind=kind, case=tag, **row)
        yield dict(kind=kind, case=tag, op="score", target=result["target"],
                   joint=result["joint"], first=result["first"], split=result["split"])


def run():
    old = json.loads((HERE / "old.json").read_bytes())["4"]
    peers = (Peer("send"), Peer("read"))
    data, log = {}, []
    try:
        for kind in KINDS:
            data[kind] = {}
            for mode, size in SIZES.items():
                packet = cohort(kind, 4, old[kind], cases(mode), METHODS, peers)
                require(packet["totals"]["runs"] == size, (kind, mode, "size"))
                data[kind][mode] = packet
            data[kind]["twins"] = paired(kind, old[kind], peers)
            log.extend(examples(kind, old[kind], peers))
    finally:
        for peer in peers:
            peer.close()
    return data, log


def encode(data):
    return json.dumps(data, sort_keys=True, separators=(",", ":")) + "\n"


if __name__ == "__main__":
    data, log = run()
    sys.stdout.write(encode(data))
    sys.stderr.write("".join(map(encode, log)))
