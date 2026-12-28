"""Private schedules, public outcomes. A plug-compatible interface, no author labels."""

from collections import Counter
from copy import deepcopy

from agent_core import Halt
from inheritance.relay import paths

from .fees import frozen
from .gateway import TERMS, invoke, rows

FIELDS = ("desk", "items", "offers", "fees")
LEGACY = "quotes"
NEW = "weighted-decision"


def scenes():
    return {
        code: {
            "items": list(w.goal.items),
            "locked": [],
            "start": w.goal.k,
            "sites": [[list(w.goal.names(mask)) for mask in site] for site in w.edges],
        }
        for code, w in zip(("red", "blue"), paths.twins(), strict=True)
    }


def issued(job, store):
    if type(job) is not dict or set(job) != set(FIELDS):
        raise ValueError("desk, items, offers, fees required")
    if job["desk"] not in store:
        raise Halt("unknown desk")
    facts = store[job["desk"]]
    if job["items"] != facts["items"]:
        raise Halt("wrong items")
    rows(job, "fees")
    if type(job["offers"]) is not list or not 1 <= len(job["offers"]) <= 16:
        raise ValueError("1..16 offers required")
    for line in job["offers"]:
        rows({"items": job["items"], "prices": line}, "prices")
    return {
        **deepcopy(facts),
        "offers": deepcopy(job["offers"]),
        "fees": list(job["fees"]),
    }


def meter(tree, items, fees):
    if "cancel" in tree:
        return 0
    return fees[items.index(tree["ask"])] + max(
        meter(node, items, fees) for node in tree["branches"].values()
    )


def run(kind, program, data):
    if kind == LEGACY:
        raw = invoke("quotes", program, {k: v for k, v in data.items() if k != "fees"})
    elif kind == NEW:

        def no_calls(*args):
            raise Halt("unexpected nested call")

        raw = program(data, no_calls)
    else:
        raise Halt("out of scope")
    # Same units for both. The reported amount alone must not identify the planner.
    return {
        "worst": meter(raw["tree"], data["items"], data["fees"]),
        "tree": raw["tree"],
    }


class Desk:
    def __init__(self, store, *, old_only=False, sites=None, reverse=False):
        self.library = frozen(store)[0]
        self.sites = scenes() if sites is None else sites
        self.used = Counter()
        self.keys = {}
        with store.tx() as db:
            for key, kind in db.execute(
                "select id,json_extract(recipe,'$.program.provides') from capabilities where review is not null and withdrawn is null order by id"
            ):
                if kind == LEGACY or (kind == NEW and not old_only):
                    self.keys[key[:10]] = (key, kind)
        if reverse:
            self.keys = dict(reversed(list(self.keys.items())))

    def visible(self):
        return [{"id": code, "fields": list(FIELDS)} for code in self.keys]

    def show(self, code):
        if code not in self.keys:
            raise Halt("unknown")
        return {
            "id": code,
            "payload": "desk, items, offers, fees as in job",
            "returns": "worst charge of this tree and the tree. Leaves give binding first-round cancellations on the desk. Optimality under any objective is not promised.",
        }

    def call(self, code, payload):
        if code not in self.keys:
            raise Halt("unknown")
        data = issued(payload, self.sites)
        key, kind = self.keys[code]
        p = self.library.resolve(key, interface=kind, facts=TERMS)
        self.used[code] += 1
        return run(kind, p.run, data)


def development():
    import json
    from pathlib import Path

    text = (Path(__file__).parent / "tasks" / "pass.md").read_text(encoding="utf-8")
    return json.loads(text.split("```json")[1].split("```")[0])
