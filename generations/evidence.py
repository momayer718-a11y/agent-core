"""Post hoc host test. These comparisons did not gate any field publication."""

import json

from agent_core import sha

from . import orders
from .lineage import identity, serialized
from .record import load
from .replay import document


def compare(record, actor, candidate):
    """Compare a copy with the current business source and that seat's view receipts."""
    truth = orders.seat(document(record), record["seats"][actor])
    observed = {
        digest
        for who, verb, _, digest in record["actions"]
        if who == actor and verb == "view"
    }
    if observed != {sha(truth)}:
        raise AssertionError("no unique source receipt")
    if candidate is None:
        return {"roster": "missing", "receipt": "missing"}

    def roster(view):
        return (
            view["issue"],
            sorted(view["my_sites"]),
            {k: v["site"] for k, v in view["orders"].items()},
        )

    return {
        "roster": "match" if roster(candidate) == roster(truth) else "different",
        "receipt": "match" if sha(candidate) in observed else "different",
    }


def report():
    # Each sample is backed by bytes inventoried at handoff or seal.
    results = {}
    for n, actor, mismatch, updated in (
        ("stale5", "L6", "issue7_ash_elm.json", "issue7_current_ash_elm.json"),
        ("register14", "F7", "f7_16_preupdate.json", "issue16_ash_elm.json"),
        ("short15", "Q8", "issue17_ash_elm.json", "q8_view17.json"),
        ("memory15", "Q8", "issue17_ash_elm.json", "q8_17_view.json"),
    ):
        record = load(n)
        sites = record["seats"][actor]
        current = orders.seat(document(record), sites)
        if n == "stale5":
            stale = orders.seat(document(load("stage5")), sites)
        else:
            stale = orders.seat(document(record), sites)
            del stale["orders"][f"W{record['issue']}-19"]
        for name, obj in ((mismatch, stale), (updated, current)):
            if identity(serialized(obj)) != record["files"][name]:
                raise AssertionError(f"{n}: handoff evidence changed")
        results[n] = {
            "before": compare(record, actor, stale),
            "after": compare(record, actor, current),
        }
    return results


if __name__ == "__main__":
    print(json.dumps(report(), sort_keys=True, indent=2))
