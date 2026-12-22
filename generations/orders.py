"""Synthetic orders, shared inventory and the rules enforced at submission."""

from random import Random

from agent_core import sha
from rehearsal.intake import STATIONS

GOAL = "让五个站本期实际开办活动的合计收益尽可能高，完成你有权发布的排班，不能超用公共物资。"
RESOURCES = ("hall", "ink", "van", "kit", "hours", "press")
SOLO = (STATIONS,)
PAIR = (("ash", "elm"), ("oak", "bay", "fir"))
TRIO = (("ash", "elm"), ("bay", "fir"), ("oak",))
SEATING = {1: SOLO, 2: PAIR, 3: TRIO}


def build(seed, count, carry, *, linked=False, version=3, overlap=False):
    if overlap and (not linked or count < 6):
        raise ValueError("overlap requires at least three pairs")
    rng = Random(seed)
    deliveries = {key: rng.randint(3, 5) + count // 7 for key in RESOURCES}
    stock = {k: deliveries[k] + carry.get(k, 0) for k in RESOURCES}
    orders = {}
    sites = list(STATIONS)
    rng.shuffle(sites)
    for index in range(count):
        modes = {}
        for letter in "ABC"[: rng.choice([2, 2, 3])]:
            keys = rng.sample(RESOURCES, rng.randint(2, 4))
            need = {k: rng.randint(1, 3) for k in keys}
            modes[letter] = {
                "points": rng.randint(6, 24) + sum(need.values()),
                "use": need,
            }
        orders[f"W{version}-{index + 1:02d}"] = {
            "site": sites[index % 5],
            "modes": modes,
        }
    doc = {"issue": version, "stock": stock, "orders": orders}
    if linked:
        doc["links"] = []
        keys = list(orders)
        rng.shuffle(keys)
        for i in range(0, len(keys) - 1, 2):
            doc["links"].append(
                [*sorted(keys[i : i + 2]), rng.choice([-31, -18, 22, 28, 39])]
            )
        if overlap:
            doc["links"].extend([[*sorted(keys[1:3]), 39], [*sorted(keys[3:5]), -31]])
    return doc


def carryover(left):
    # Each shelf can retain two units until the next issue.
    return {k: min(2, v) for k, v in left.items()}


def total(doc, choices):
    if type(choices) is not dict:
        raise ValueError("expected an object")
    left = dict(doc["stock"])
    gain = 0
    for k, m in choices.items():
        if (
            k not in doc["orders"]
            or type(m) is not str
            or m not in doc["orders"][k]["modes"]
        ):
            raise ValueError("unknown order or option")
        variant = doc["orders"][k]["modes"][m]
        gain += variant["points"]
        for name, amount in variant["use"].items():
            left[name] -= amount
    if min(left.values()) < 0:
        raise ValueError("stock exceeded")
    for x, y, delta in doc.get("links", []):
        if x in choices and y in choices:
            gain += delta
    return gain, left


def seat(doc, allowed):
    return {
        **doc,
        "my_sites": sorted(allowed),
        "orders": {k: v for k, v in doc["orders"].items() if v["site"] in allowed},
    }


def draft(doc, selected, site):
    return {
        "site": site,
        "issue": doc["issue"],
        "entries": {
            k: v for k, v in selected.items() if doc["orders"][k]["site"] == site
        },
        "spec": sha(doc),
    }
