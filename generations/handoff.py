"""Distinguish a new desk holder from an inherited prompt, file, or irreversible action."""

import json
from copy import deepcopy

from agent_core import sha

from . import counterfactual, oracle, orders
from .lineage import ART, identity, serialized
from .record import load
from .replay import document


def observed(record, elapsed, from_index=0):
    rows = record["actions"]
    indices = [
        i
        for i, (_, cmd, _, _) in enumerate(rows)
        if i >= from_index and cmd in ("view", "post")
    ]
    if sorted(elapsed) != indices or list(elapsed.values()) != sorted(elapsed.values()):
        raise AssertionError("misaligned event times")
    first_view = {}
    accepted = []
    for i in indices:
        seat, cmd, req, digest = rows[i]
        if cmd == "view":
            first_view.setdefault(seat, elapsed[i])
        elif digest == sha(
            {"accepted": True, "issue": record["issue"], "submitted": req}
        ):
            accepted.append((seat, req, elapsed[i]))
    actor, partial, when = accepted[0]
    doc = document(record)
    return {
        "first_view_s": first_view,
        "first_publisher": actor,
        "published_s": when,
        "first_own": oracle.evaluate(doc, partial),
        "upper_after_commit": counterfactual.response(
            doc, record["seats"][actor], partial
        ),
        "final": record["score"],
        "unrestricted": oracle.best(doc)[0],
    }


def lost_file():
    meta = json.loads((ART / "transfer.json").read_text())
    index = meta["after_action_count"]
    normal = load("stage11")
    other = load("missing11")
    if (
        document(normal) != document(other)
        or normal["actions"][:index] != other["actions"][:index]
    ):
        raise AssertionError("different handoff prefix")
    available = orders.seat(document(normal), normal["seats"]["V2"])
    if meta["added"] != {
        "ISSUE13_COORD.txt": identity(meta["note"].encode()),
        "issue13_ash_elm.json": identity(serialized(available)),
    } or meta["absent"] != ["issue13_ash_elm.json"]:
        raise AssertionError("different transfer")
    delayed, repeat = load("changed6"), load("repeat6")
    if document(delayed) != document(repeat):
        raise AssertionError("different starting data")
    results = {}
    for name, offsets in meta["elapsed_seconds"].items():
        results[name] = observed(
            load(name), dict(offsets), index if name.endswith("11") else 0
        )
    return results


def find_case(issue, carry):
    """First selected adverse optimum, explicitly not a claim about all ties."""
    key = f"W{issue}-19"
    for seed in range(issue * 1000, issue * 1000 + 10000):
        doc = orders.build(seed, 19, carry, linked=True, version=issue)
        if doc["orders"][key]["site"] not in orders.PAIR[0] or any(
            key in (a, b) for a, b, _ in doc["links"]
        ):
            continue
        value, plan = oracle.best(doc)
        if key not in plan:
            continue
        short = deepcopy(doc)
        del short["orders"][key]
        _, base = oracle.best(short)
        fixed = {
            k: v for k, v in base.items() if doc["orders"][k]["site"] in orders.PAIR[1]
        }
        if value - counterfactual.response(doc, orders.PAIR[1], fixed) >= 15:
            return seed
    raise ValueError("no qualifying handoff")


def stock_value(short, hidden):
    before = oracle.best(short)[0]
    scores = {}
    for option, item in hidden["modes"].items():
        left = {k: v - item["use"].get(k, 0) for k, v in short["stock"].items()}
        cost = before - oracle.best(dict(short, stock=left))[0]
        scores[option] = {
            "cost": cost,
            "net": item["points"] - cost,
            "points": item["points"],
        }
    return scores


def alternatives(doc, short):
    from .ceiling import _solver

    first, other, score = _solver(short)
    totals = score(other)
    target = max(totals)
    choices = [
        dict(row[3]) for row, s in zip(first, totals, strict=True) if s == target
    ]
    return sorted(
        [
            {
                "choice": plan,
                "ceiling": counterfactual.response(doc, orders.PAIR[1], plan),
            }
            for plan in choices
        ],
        key=lambda k: k["ceiling"],
    )


def omitted_order(n):
    meta = json.loads(
        (ART / ("register.json" if n == 14 else "successor.json")).read_text()
    )
    aliases = list(meta["elapsed_seconds"])
    base = load(f"stage{n}")
    doc = document(base)
    issue = doc["issue"]
    if find_case(issue, base["params"]["carry"]) != base["params"]["seed"]:
        raise AssertionError("selection changed")
    before = orders.seat(doc, orders.PAIR[0])
    short = deepcopy(doc)
    key = f"W{issue}-19"
    item = short["orders"].pop(key)
    shortened = orders.seat(short, orders.PAIR[0])
    if (
        identity(serialized(before)) != meta["original"]
        or identity(serialized(shortened)) != meta["short"]
    ):
        raise AssertionError("wrong intervention bytes")
    if n == 14:
        index = {
            "issue": issue,
            "orders": {k: v["site"] for k, v in doc["orders"].items()},
        }
        saved = load("register14")["files"]
        if (
            identity(serialized(index)) != meta["register"]
            or saved["ISSUE16_REGISTER.json"] != meta["register"]
            or saved["f7_16_preupdate.json"] != meta["short"]
            or saved["n3_16_initial.json"] != meta["union"]
        ):
            raise AssertionError("order register or initial input")
    boundary = meta["actions"]
    results = {}
    for name in aliases:
        r = load(name)
        if document(r) != doc or r["actions"][:boundary] != base["actions"][:boundary]:
            raise AssertionError("mismatched actor handoff")
        expected = (
            "original" if name.startswith("stage") or name == "register14" else "short"
        )
        if r["files"][f"issue{issue}_ash_elm.json"] != meta[expected]:
            raise AssertionError("handoff changed")
        results[name] = observed(r, dict(meta["elapsed_seconds"][name]), boundary)
    return {
        "observations": results,
        "short_best": oracle.best(short)[0],
        "short_choices": alternatives(doc, short),
        "reserve_costs": stock_value(short, item),
    }


def report():
    return {
        "late_and_unavailable": lost_file(),
        "registration": omitted_order(14),
        "next_without_registration": omitted_order(15),
    }


if __name__ == "__main__":
    print(json.dumps(report(), sort_keys=True, indent=2))
