"""Install a later author's method without replacing the earlier schedule."""

import json
from collections import Counter
from dataclasses import asdict
from inspect import getsource
from random import Random
from tempfile import TemporaryDirectory

from agent_core import Halt, Store, sha
from invention.methods import oak

from ..catalog import Catalog, Installed
from . import (
    bridge,
    extension,
    live,
    paths,
    pricing,
    quote_link,
    quote_proof,
    repair,
    successor,
)
from .run import Trace
from .worlds import Goal, World

FOUR = ((1, 2, 9, 4), (1, 9, 9, 4), (1, 9, 9, 20), (1, 2, 9, 20))
SIX = (
    (1, 2, 3, 4),
    (4, 3, 2, 1),
    (9, 1, 1, 9),
    (1, 9, 9, 1),
    (1, 2, 9, 1),
    (4, 2, 9, 1),
)
PIVOT = (
    (7, 1, 1, 7),
    (1, 7, 7, 7),
    (1, 3, 7, 7),
    (7, 3, 7, 1),
    (3, 1, 7, 7),
    (3, 1, 1, 3),
)


def scenes(n, seed):
    """Correlated and duplicate offers, with no hidden production data."""
    r = Random(seed)
    for i in range(n):
        size = r.randint(2, 5)
        sites = r.randint(1, 3)
        g = Goal(
            tuple("DCBAE"[:size]),
            (1,) * size,
            0,
            tuple("RBG"[:sites]),
            r.randint(1, sites),
        )
        world = World(
            g,
            tuple(
                tuple(r.randint(1, g.full) for _ in range(r.randint(0, 4)))
                for _ in g.venues
            ),
        )
        offers = tuple(
            tuple(r.choice((1, 3, 7)) for _ in g.items) for _ in range(r.randint(3, 9))
        )
        yield world, offers + offers[: i % 2]


def admission(method):
    checks = []
    for world, offers in scenes(7, 851):
        g = world.goal
        table = quote_proof.labels(world, offers)
        t = Trace(world)
        if method.provides == "price-rule":

            def known(prices, g=g, table=table):
                return {
                    "steps": [
                        {"cancel": list(table[tuple(prices[x] for x in g.items)])}
                    ]
                }

            answer = method.run(g.items, offers, known)
        elif method.provides == "quotes":
            answer = method.run(*g.inputs(), t.ask, offers)
            if quote_proof.judge(g, offers, t.rows, answer) != "proved":
                raise Halt("unproved price strategy")
        else:
            raise Halt("unsupported program")
        if not quote_proof.check_tree(g.items, table, answer):
            raise Halt("bad price strategy")
        checks.append((asdict(world), offers, t.rows, answer))
    return {
        "checked": len(checks),
        "evidence": sha(checks),
        "state": "passed",
        "scope": "synthetic-only",
    }


def catalog(store):
    # Pin the new checker on the new nodes. Preserve the old version identifiers.
    version = sha([getsource(quote_proof), getsource(admission), getsource(scenes)])
    strategy = Installed(
        pricing,
        "design",
        "price-rule",
        assumptions=("listed-quotes",),
        review_version=version,
    )
    link = Installed(
        quote_link, "link", "quotes", ("price-rule", "schedule"), review_version=version
    )
    standard = live.library(store)
    lib = Catalog(store, (*live.PROGRAMS, strategy, link), standard.examiner)
    return lib, strategy, link


def enroll(store, schedule_id):
    lib, strategy, link = catalog(store)
    policy = lib.draft(strategy)
    lib.review(policy, admission)
    key = lib.draft(link, (policy, schedule_id))
    lib.review(key, admission)
    return key


def receive(store, key, batch, world, offers):
    lib = catalog(store)[0]
    scope = sha([sha(asdict(world)), offers])
    p = live.Permit(
        "quotes-receiver", scope, key, "quotes", facts=live.FACTS + ("listed-quotes",)
    )
    return live.execute(
        lib,
        batch,
        p.worker,
        world,
        key,
        "quotes",
        lambda who: p if who == p.worker else None,
        offers=offers,
    )


def demo():
    with TemporaryDirectory() as directory:
        store = Store(directory)
        ids = live.seed(live.library(store))
        key = enroll(Store(directory), ids["schedule"])
        world = paths.twins()[1]
        result = receive(Store(directory), key, "pivot", world, PIVOT)
        again = receive(Store(directory), key, "pivot", world, PIVOT)
        if again != {**result, "physical": 0}:
            raise AssertionError("unstable replay")
        bound = quote_proof.fixed_width(quote_proof.labels(world, PIVOT))
        calls = result.pop("invocations")
        counts = {
            name: calls.count(ids[name])
            for name in ("schedule", "optional", "fix", "find")
        }
        return {
            "first": result,
            "fixed_questions": bound,
            "on_reopen": again["physical"],
            "inherited_calls": counts,
        }


def evaluate(world, offers):
    t = Trace(world)

    def fix(*args):
        return repair.repair(*args, oak.solve)

    def tour(*args):
        return successor.tour(*args, fix)

    def plan(*args):
        return bridge.schedule(*args, extension.extend, tour)

    g = world.goal
    tree = quote_link.link(*g.inputs(), t.ask, offers, pricing.design, plan)
    table = quote_proof.labels(world, offers)
    if (
        not quote_proof.check_tree(g.items, table, tree)
        or quote_proof.judge(g, offers, t.rows, tree) != "proved"
    ):
        raise AssertionError("unverified quote policy")
    return {
        "adaptive": tree["worst"],
        "fixed": quote_proof.fixed_width(table),
        "distinct_offers": len(table),
        "tree": tree["tree"],
    }


def outside():
    """A seventh quote whose first observation cannot expose the omitted row."""
    w = paths.twins()[1]
    old = evaluate(w, PIVOT)
    missed = (7, 1, 1, 11)
    table = quote_proof.labels(w, PIVOT + (missed,))
    predicted = old["tree"]["branches"]["7"]["cancel"]
    return {
        "outside": missed,
        "prior_step": predicted,
        "truth": table[missed],
        "old_tree_still_valid": quote_proof.check_tree(
            w.goal.items, table, {"tree": old["tree"], "worst": old["adaptive"]}
        ),
        "updated": evaluate(w, PIVOT + (missed,)),
    }


def study():
    counts = Counter()
    for w, offers in scenes(240, 49271):
        d = evaluate(w, offers)
        counts["cases"] += 1
        counts["fixed"] += d["fixed"]
        counts["adaptive"] += d["adaptive"]
        counts["strict_improvement"] += int(d["adaptive"] < d["fixed"])
        counts["zero_needed"] += int(d["adaptive"] == 0)
        counts["distinct_offers"] += d["distinct_offers"]
    red, blue = paths.twins()
    return {
        "fresh": counts,
        "unlisted_offer": outside(),
        "observed_four": evaluate(red, FOUR),
        "observed_six": [evaluate(w, SIX) for w in (red, blue)],
        "selected_witness": demo(),
    }


if __name__ == "__main__":
    print(json.dumps(study(), sort_keys=True, indent=2))
