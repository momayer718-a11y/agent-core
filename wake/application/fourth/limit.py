"""No-data limit for named actions. Independent of the planner, price and storage."""
from itertools import permutations, product
import json


def exhaustive(size):
    names = "ABC"[:size]
    by_mask = {}
    total_best = 0
    total_guaranteed = 0
    for bits in product("01", repeat=size):
        mask = "".join(bits)
        need = {}
        for perm in permutations(names):
            required = "".join(sorted(name for bit, name in zip(bits, perm) if bit == "1"))
            need["".join(perm)] = required
        scores = {}
        for actions in product("CR", repeat=size):
            sent = "".join(name for name, a in zip(names, actions) if a == "R")
            scores["".join(actions)] = sum(sent == value for value in need.values())
        safe = []
        for actions in product("?CR", repeat=size):
            if all((a == "?" or (a == "R") == (name in pending))
                   for pending in need.values() for name, a in zip(names, actions)):
                safe.append("".join(actions))
        best = max(scores.values())
        total_best += best
        if best == len(need):
            total_guaranteed += best
        by_mask[mask] = dict(need=need, forced_hits=scores, safe=safe, best=best)
    return dict(histories=len(need) * len(by_mask), guaranteed=total_guaranteed,
                best_forced=total_best, by_mask=by_mask)


def proof():
    values = {str(n): exhaustive(n) for n in (1, 2, 3)}
    if values["1"]["guaranteed"] != 2:
        raise ValueError("one target")
    pair = values["2"]["by_mask"]["10"]
    if pair["safe"] != ["??"] or pair["need"] != {"AB": "A", "BA": "B"}:
        raise ValueError("two targets")
    triple = values["3"]
    for mask, group in triple["by_mask"].items():
        if 0 < mask.count("1") < 3:
            if group["safe"] != ["???"] or group["best"] != 2:
                raise ValueError("unexpected escape")
    if (triple["guaranteed"], triple["best_forced"]) != (12, 24):
        raise ValueError("check upper bound")
    return values


if __name__ == "__main__":
    print(json.dumps(proof(), indent=2, sort_keys=True))
