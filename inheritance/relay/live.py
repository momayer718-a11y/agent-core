"""Use a reviewed, installed chain in a new Core job with fresh authority."""

from dataclasses import asdict, dataclass
from inspect import getsource

from agent_core import Halt, sha
from invention import proof, trial
from invention.host import Contract, Workspace
from invention.methods import oak

from ..catalog import Catalog, Installed
from . import (
    adapter,
    bridge,
    evidence,
    extension,
    independent,
    quote_proof,
    repair,
    schedule_truth,
    successor,
    worlds,
)
from .run import Trace

ASSUMPTIONS = ("stable", "empty-safe", "monotone")
TERMS = ("positive", "all-ties")
FACTS = ASSUMPTIONS + TERMS
FIND = Installed(oak, "solve", "conflicts", assumptions=ASSUMPTIONS)
FIX = Installed(repair, "repair", "repairs", ("conflicts",), TERMS)
OPTIONAL = Installed(successor, "tour", "tour", ("repairs",))
COMPOSE = Installed(adapter, "tour", "tour", ("repairs",))
DIRECT = Installed(independent, "tour", "tour", assumptions=FACTS)
FOURTH = Installed(extension, "extend", "commitment-rule", assumptions=FACTS)
JOIN = Installed(bridge, "schedule", "schedule", ("commitment-rule", "tour"))
PROGRAMS = (FIND, FIX, OPTIONAL, COMPOSE, DIRECT, FOURTH, JOIN)


def library(store):
    suite = sha(
        [
            getsource(module)
            for module in (proof, trial, evidence, schedule_truth, worlds)
        ]
        + [getsource(examine), "admission-1"]
    )
    return Catalog(store, PROGRAMS, suite)


def examine(plan):
    """Small *admission* checks, disjoint from the larger external study."""
    typ = plan.provides
    records = []
    for case in list(schedule_truth.schedules(10, 19877)) + [
        schedule_truth.commitment()
    ]:
        if typ in ("conflicts", "repairs"):
            case = worlds.World(
                evidence.Goal(
                    case.goal.items,
                    case.goal.values,
                    case.goal.protected,
                    ("audition",),
                    1,
                ),
                (case.edges[0],),
            )
        g = case.goal
        tape = Trace(case)

        def read(batch, tape=tape):
            return tape.ask("audition", batch)

        if typ == "conflicts":
            out = trial.proposal(plan.run(g.items, read), g.index)
            valid = (
                proof.check(g.full, out, [(q, a) for _, q, a in tape.rows]).state
                == "verified"
            )
        elif typ in ("repairs", "tour"):
            raw = (
                plan.run(*g.inputs()[:3], read)
                if typ == "repairs"
                else plan.run(*g.inputs(), tape.ask)
            )
            out = g.normalize(raw)
            valid = (
                out == worlds.truth(case)
                and evidence.judge(g, tape.rows, out) == "proved"
            )
        elif typ == "commitment-rule":

            def oracle(prices, locked, k, g=g, case=case):
                terms = evidence.Goal(
                    g.items,
                    tuple(prices[x] for x in g.items),
                    sum(g.index[x] for x in locked),
                    g.venues,
                    k,
                )
                test = worlds.World(terms, case.edges)
                return [terms.names(x) for x in worlds.truth(test)]

            out = plan.run(*g.inputs()[:3], len(g.venues), g.k, oracle)
            valid = out == schedule_truth.score(case)
        elif typ == "schedule":
            out = plan.run(*g.inputs(), tape.ask)
            valid = (
                out == schedule_truth.score(case)
                and schedule_truth.judge(g, tape.rows, out) == "proved"
            )
        else:
            raise Halt("unrecognized exam")
        if not valid or tape.fault:
            raise Halt("admission failed for " + typ)
        records.append((asdict(case), out, tape.rows))
    return {
        "state": "passed",
        "checked": len(records),
        "scope": "synthetic-only",
        "evidence": sha(records),
    }


def seed(lib):
    """Curator action, never called by the consuming worker."""

    def publish(program, *parents):
        key = lib.draft(program, parents)
        lib.review(key, examine)
        return key

    find = publish(FIND)
    fix = publish(FIX, find)
    combine = publish(COMPOSE, fix)
    optional = publish(OPTIONAL, fix)
    direct = publish(DIRECT)
    rule = publish(FOURTH)
    return {
        "find": find,
        "fix": fix,
        "optional": optional,
        "combined": combine,
        "direct": direct,
        "rule": rule,
        "schedule": publish(JOIN, rule, optional),
        "alternative": publish(JOIN, rule, direct),
    }


@dataclass(frozen=True)
class Permit:
    """Supplied by the trusted host, not by the author or an inherited package."""

    worker: str
    world: str
    root: str
    interface: str
    epoch: int = 1
    facts: tuple = FACTS
    limit: int = 8000


def execute(
    lib, batch, worker, scene, root, interface, lookup, *, offers=None, probe=None
):
    """One synthetic scene per job. Completion requires the independent checker."""
    snapshot = sha(asdict(scene))
    if interface == "quotes":
        quote_proof.validate(scene.goal, offers)
        snapshot = sha([snapshot, offers])
    elif offers is not None:
        raise Halt("unexpected price list")
    if interface not in ("tour", "schedule", "quotes"):
        raise Halt("not a dispatchable interface")
    g = scene.goal
    if len(g.items) > 14 or (
        interface == "schedule"
        and (
            len(g.items) > 10
            or (g.full ^ g.protected).bit_count() > 8
            or len(g.venues) > 5
        )
    ):
        raise Halt("outside the finite verifier")
    calls = []

    def permission():
        permit = lookup(worker)
        if permit is None or (
            permit.worker,
            permit.world,
            permit.root,
            permit.interface,
        ) != (worker, snapshot, root, interface):
            raise Halt("missing fresh authority")
        return permit

    def current():
        permit = permission()
        lib.resolve(root, interface=interface, facts=permit.facts)
        return Contract(
            {
                "tour": "minimum loss",
                "schedule": "irreversible plan",
                "quotes": "minimum worst-case checks",
            }[interface],
            interface,
            snapshot,
            worker,
            permit.epoch,
            lib.examiner,
            "rehearse",
            permit.limit,
        )

    contract = current()
    plan = lib.resolve(root, interface=interface, facts=permission().facts, trace=calls)
    space = Workspace(lib.store, batch, contract, current)
    method = space.offer("linked-" + interface, root, {"chain": plan.chain})
    refs = []
    rows = []
    physical = 0

    def ask(venue, batch):
        if venue not in g.venues:
            raise Halt("unknown theatre")
        masks = trial.queries(batch, g.index)
        query = [venue, list(masks)]

        def sensor(question):
            nonlocal physical
            if current() != contract:
                raise Halt("authority changed")
            physical += len(masks)
            readings = scene.read(*question)
            if probe is not None:
                probe()
            return list(readings)

        key, answers = space.observe(method, query, len(masks), sensor)
        refs.append(key)
        rows.extend((venue, q, y) for q, y in zip(masks, answers, strict=True))
        return tuple(answers)

    output = (
        plan.run(*g.inputs(), ask, offers)
        if interface == "quotes"
        else plan.run(*g.inputs(), ask)
    )

    def review():
        if interface == "tour":
            verdict = evidence.judge(g, rows, g.normalize(output))
        elif interface == "quotes":
            verdict = quote_proof.judge(g, offers, rows, output)
        else:
            verdict = schedule_truth.judge(g, rows, output)
        return {"state": verdict}

    verdict = space.assess(method, output, refs, review)
    if verdict["state"] != "proved":
        raise Halt("output not proved")
    job = lib.store.get(batch)
    return {
        "answer": output,
        "verdict": verdict["state"],
        "physical": physical,
        "spent": job["used"],
        "held": job["held"],
        "logical": len(rows),
        "invocations": calls,
    }
