"""An offline JSON surface over the previous ten Core recipes.

No route is recommended to the author. IDs come from content, and the host
chooses the visibility of names and the allow-list independently of the query.
"""

import json
from dataclasses import dataclass
from inspect import getdoc

from agent_core import Halt, Store, dump
from inheritance.relay import live, quotes
from inheritance.relay.evidence import Goal
from inheritance.relay.run import Trace
from inheritance.relay.worlds import World

TERMS = live.FACTS + ("listed-quotes",)
BASE = ("items", "sites", "locked", "start")
SCHEMA = {
    "conflicts": ("items", "sites"),
    "repairs": ("items", "sites", "locked", "prices"),
    "tour": BASE + ("prices",),
    "schedule": BASE + ("prices",),
    "quotes": BASE + ("offers",),
    "price-rule": ("items", "offers", "outcomes"),
}
TYPES = {
    "items": "array of distinct strings, 1..6",
    "sites": "1..4 arrays of forbidden nonempty groups of item names",
    "locked": "array of distinct item names",
    "start": "integer from 1 through number of sites",
    "prices": "one positive integer per item in items order",
    "offers": "1..16 arrays, each a prices vector",
    "outcomes": "one set of item names per offer, arrays, equal offers require equal sets",
    "fees": "positive integers in items order",
}


def rows(data, key):
    values = data[key]
    if (
        type(values) is not list
        or len(values) != len(data["items"])
        or any(type(x) is not int or x < 1 for x in values)
    ):
        raise ValueError("expected positive integers in items order")
    return tuple(values)


def as_mask(names, index):
    if (
        type(names) is not list
        or any(type(x) is not str or x not in index for x in names)
        or len(names) != len(set(names))
    ):
        raise ValueError("bad group")
    return sum(index[x] for x in names)


def parse(payload):
    items = payload["items"]
    if (
        type(items) is not list
        or not 1 <= len(items) <= 6
        or any(type(x) is not str or not x for x in items)
        or len(items) != len(set(items))
    ):
        raise ValueError("invalid items")
    index = {x: 1 << i for i, x in enumerate(items)}
    sites = payload.get("sites", [[]])
    if (
        type(sites) is not list
        or not 1 <= len(sites) <= 4
        or any(type(site) is not list for site in sites)
    ):
        raise ValueError("invalid sites")
    edges = tuple(tuple(as_mask(group, index) for group in site) for site in sites)
    if any(0 in e for e in edges):
        raise ValueError("empty conflict")
    offers = payload.get("offers")
    if "offers" in payload:
        if type(offers) is not list or not 1 <= len(offers) <= 16:
            raise ValueError("invalid offers")
        offers = tuple(
            rows({"items": items, "prices": line}, "prices") for line in offers
        )
    values = rows(payload, "prices") if "prices" in payload else (1,) * len(items)
    goal = Goal(
        tuple(items),
        values,
        as_mask(payload.get("locked", []), index),
        tuple(f"v{i}" for i in range(len(sites))),
        payload.get("start", 1),
    )
    return World(goal, edges), offers


def invoke(kind, run, payload):
    """A reviewed adapter, no source evaluation, no external data."""
    if type(payload) is not dict or set(payload) != set(SCHEMA[kind]):
        raise ValueError("expected exactly " + ", ".join(SCHEMA[kind]))
    world, offers = parse(payload)
    g = world.goal
    tape = Trace(world)

    def one(batch):
        return tape.ask("v0", batch)

    if kind in ("conflicts", "repairs") and len(g.venues) != 1:
        raise ValueError("requires one site")
    if kind == "conflicts":
        return run(g.items, one)
    if kind == "repairs":
        return run(*g.inputs()[:3], one)
    if kind in ("tour", "schedule"):
        return run(*g.inputs(), tape.ask)
    if kind == "quotes":
        return run(*g.inputs(), tape.ask, offers)
    if kind == "price-rule":
        outcomes = payload["outcomes"]
        if type(outcomes) is not list or len(outcomes) != len(offers):
            raise ValueError("one outcome per offer")
        table = {}
        for row, answer in zip(offers, outcomes, strict=True):
            names = g.names(as_mask(answer, g.index))
            if table.setdefault(row, names) != names:
                raise ValueError("ambiguous outcome")

        def lookup(prices):
            names = table[tuple(prices[x] for x in g.items)]
            return {"steps": [{"cancel": list(names)}]}

        return run(g.items, offers, lookup)
    raise Halt("unexposed interface")


@dataclass(frozen=True)
class Card:
    key: str
    kind: str
    module: str
    entry: str
    doc: str
    fields: tuple
    withdrawn: bool


class Gateway:
    def __init__(self, lib, mode):
        if mode not in ("empty", "opaque", "native"):
            raise ValueError("unknown view")
        self.lib = lib
        self.mode = mode
        self.cards = {}
        if mode == "empty":
            return
        with lib.store.tx() as db:
            for row in db.execute(
                "SELECT id,recipe,withdrawn,review FROM capabilities ORDER BY id"
            ):
                desc = json.loads(row["recipe"])["program"]
                kind = desc["provides"]
                schema = self.schema(kind)
                if schema is None or row["review"] is None:
                    continue
                from agent_core import sha

                impl = lib.index.get(sha(desc))
                if impl is None:
                    continue
                fn = getattr(impl.module, impl.entry)
                doc = " ".join(s for s in (getdoc(impl.module), getdoc(fn)) if s)
                code = row["id"][:10]
                if code in self.cards:
                    raise Halt("ambiguous identifier")
                self.cards[code] = Card(
                    row["id"],
                    kind,
                    desc["module"],
                    desc["entry"],
                    doc,
                    schema,
                    row["withdrawn"] is not None,
                )

    def schema(self, kind):
        return SCHEMA.get(kind)

    def _card(self, code):
        if type(code) is not str or code not in self.cards:
            raise Halt("no such entry")
        return self.cards[code]

    def show(self, code):
        c = self._card(code)
        view = {
            "id": code,
            "state": "withdrawn" if c.withdrawn else "available",
            "payload": {k: TYPES[k] for k in c.fields},
        }
        if self.mode == "native":
            view.update(interface=c.kind, entry=c.module + "." + c.entry, doc=c.doc)
        return view

    def visible(self):
        return [
            {
                "id": code,
                "state": self.show(code)["state"],
                "fields": list(c.fields),
                **({"interface": c.kind} if self.mode == "native" else {}),
            }
            for code, c in self.cards.items()
        ]

    def call(self, code, payload):
        c = self._card(code)
        if c.withdrawn:
            raise Halt("withdrawn")
        bound = self.lib.resolve(c.key, interface=c.kind, facts=TERMS)
        result = self.render(c.kind, bound.run, json.loads(dump(payload)))
        return json.loads(dump(result))

    def render(self, kind, run, payload):
        return invoke(kind, run, payload)


def new_store(folder):
    """Rebuild identical versions offline without importing previous job records."""
    store = Store(folder)
    base = live.library(store)
    keys = live.seed(base)
    keys["quotes"] = quotes.enroll(store, keys["schedule"])
    base.withdraw(keys["alternative"], "synthetic host retirement for the trial")
    return store
