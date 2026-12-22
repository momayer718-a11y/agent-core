"""Controlled changes to synthetic input before admitting any participant."""

import json
from copy import deepcopy

from agent_core import dump

from . import city
from .counterfactual import response
from .oracle import best
from .orders import seat

# These are post hoc witnesses identified by an independent audit.
WITNESSES = {
    6: ("K9", "W6-06", "A", 31, 17),
    7: ("H2", "W7-18", "C", 16, 21),
    9: ("S1", "W9-03", "A", 9, 17),
}


def alternative(doc):
    _, key, mode, before, after = WITNESSES[doc["issue"]]
    edited = deepcopy(doc)
    item = edited["orders"][key]["modes"][mode]
    if item["points"] != before:
        raise ValueError("wrong starting issue")
    item["points"] = after
    return edited


def witness(doc, record):
    code = WITNESSES[doc["issue"]][0]
    first = next(a[0] for a in record["actions"] if a[1] == "post")
    sites = record["seats"][code]
    others_changed = alternative(doc)
    visible = seat(doc, sites)
    if code != first or visible != seat(others_changed, sites):
        raise AssertionError("not the same observation for the initial publisher")

    def mine(plan):
        return {k: v for k, v in plan.items() if k in visible["orders"]}

    locked = mine(record["plan"])
    with_lock = response(others_changed, sites, locked)
    new_max, new_plan = best(others_changed)
    if with_lock >= new_max:
        raise AssertionError("a seat can keep its initial commitment")
    return {
        "seat": code,
        "locked": with_lock,
        "replanned": new_max,
        "initial": locked,
        "other": mine(new_plan),
    }


def amend_seven(root):
    """Only call on an isolated copy with the original orders and no actions."""
    with city.db(root) as con:
        row = con.execute(
            "SELECT doc FROM issues WHERE issue=7 AND closed=0"
        ).fetchone()
        if row is None or con.execute("SELECT 1 FROM actions WHERE issue=7").fetchone():
            raise ValueError("must be before any observation")
        doc = alternative(json.loads(row["doc"]))
        con.execute("UPDATE issues SET doc=? WHERE issue=7", (dump(doc),))
        return doc
