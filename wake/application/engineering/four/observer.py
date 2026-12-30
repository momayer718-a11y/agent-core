"""Quantity bounds from arrived observations only. No access to the warehouse."""

import hashlib
import json


def encode(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"))


def fingerprint(obj):
    return hashlib.sha256(encode(obj).encode()).hexdigest()


def limits(view, before, cap):
    """For each observed full endpoint, consider every interval ending there."""
    external = {t: x for t, seen, x in view["outside"] if seen < before}
    loads = {t: (offered, a, b) for t, seen, offered, a, b in view["loads"] if seen < before}
    if len(loads) != len(view["loads"]) or len(external) != len(view["outside"]):
        raise ValueError("future or duplicate input")
    point, span, last, total = [0, 0], [0, 0], [0, 0], [0, 0]
    for which in (0, 1):
        balance = 0
        for t in range(1, before):
            offered, *added = loads.get(t, (0, cap, cap))
            change = external.get(t, 0) - added[which]
            # Best suffix sum, including an empty suffix for a lower bound of zero.
            balance = max(0, balance + change)
            if t in loads:
                if added[which] < offered:
                    point[which] = max(point[which], change)
                    span[which] = max(span[which], balance)
                total[which] += added[which]
                if added[which]:
                    last[which] = t
    return {"point": point, "span": span, "last": last, "most": total}


def decide(view, before, policy):
    values = limits(view, before, policy["max_offer"])
    names = policy["names"]
    pick = {}
    for label, (stat, bound) in policy["rules"].items():
        pick[label] = [name for i, name in enumerate(names) if values[stat][i] <= bound]
    for label in ("last", "most"):
        pick[label] = names[values[label].index(max(values[label]))]
    pick["fixed"] = names[0]
    return {"limits": values, "pick": pick}
