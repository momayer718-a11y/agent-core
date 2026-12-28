"""Host-curated, separately reviewed bindings for two frozen pass solvers."""

import json
from copy import deepcopy
from dataclasses import dataclass
from inspect import getsource
from tempfile import TemporaryDirectory

from agent_core import Halt, Store, sha
from inheritance.catalog import Catalog, Installed
from inheritance.relay import audit, quotes

from . import bridge, desk, fees, gateway, handoff, oracle, passes
from .lab import fern, fog

INTERFACE = "pass-choice"
ROUTES = {
    "fern": (fern, "historical", desk.LEGACY, bridge.QUOTES),
    "fog": (fog, "weighted", desk.NEW, bridge.LARCH),
}


def samples():
    """Two desks, queries or early stops, paid cards, ties and duplicate offers."""
    for site in ("red", "blue"):
        for offers, prices, upfront in (
            (quotes.SIX, [7, 5, 20, 1], []),
            (quotes.FOUR, [9, 8, 7, 6], [3, 1, 1]),
            (quotes.PIVOT, [1] * 4, [0]),
            (quotes.FOUR[:1] * 2, [3] * 4, [0]),
        ):
            yield {
                "desk": site,
                "items": list("ABCD"),
                "offers": list(map(list, offers)),
                "fees": prices,
                "passes": [{"upfront": n, "fees": [1] * 4} for n in upfront],
            }


def examine(plan, parent, *, child=False):
    """Validate the real execution on independent labels and a threshold game."""
    if (
        parent not in (bridge.QUOTES, bridge.LARCH)
        or plan.chain[-(3 if child else 2)] != parent
    ):
        raise Halt("unapproved parent version")
    records = []
    for job in samples():
        body = passes.envelope(job)
        table = oracle.labels(desk.issued(body, desk.scenes()))
        if child:
            output = plan.run(deepcopy(job))
            valid = passes.validate(job, table, output)
        else:
            output = plan.run(parent[:10], deepcopy(body))
            tree = output["tree"]
            names, prices = body["items"], body["fees"]
            basis = [1] * len(names) if parent == bridge.QUOTES else prices
            valid = (
                set(output) == {"tree", "worst"}
                and type(output["worst"]) is int
                and oracle.measure(names, table, prices, tree) == output["worst"]
                and oracle.measure(names, table, basis, tree)
                == oracle.minimum(table, basis)
            )
        if not valid:
            raise Halt("independent review failed")
        records.append((job, sorted(table.items()), output))
    return {
        "state": "passed",
        "scope": "synthetic red/blue",
        "checked": len(records),
        "evidence": sha(records),
    }


def catalog(store):
    base, _ = fees.frozen(store)
    version = sha(
        [
            *(getsource(m) for m in (gateway, desk, audit, oracle, passes, examine)),
            desk.scenes(),
            list(samples()),
        ]
    )
    programs = {}
    for name, (author, entry, kind, parent) in ROUTES.items():
        callback = Installed(
            bridge, entry, "desk-" + parent, (kind,), review_version=version
        )
        solver = Installed(
            author, "solve", INTERFACE, (callback.provides,), review_version=version
        )
        programs[name] = (callback, solver)
    installed = [p for pair in programs.values() for p in pair]
    return Catalog(store, (*base.index.values(), *installed), base.examiner), programs


@dataclass(frozen=True)
class Binding:
    parent: str
    callback: str
    root: str


def enroll(store, name):
    """Explicit curator action. No implicit installation by a consuming job."""
    lib, programs = catalog(store)
    callback, solver = programs[name]
    parent = ROUTES[name][-1]
    adapter = lib.draft(callback, (parent,))
    lib.review(adapter, lambda p: examine(p, parent))
    root = lib.draft(solver, (adapter,))
    lib.review(root, lambda p: examine(p, parent, child=True))
    return Binding(parent, adapter, root)


def resolve(lib, binding, *, site, facts, trace=None):
    """The host chooses an approved recipe and one desk. Give only run to a worker."""
    if site not in ("red", "blue") or binding.parent not in (
        bridge.QUOTES,
        bridge.LARCH,
    ):
        raise Halt("unapproved scope")
    plan = lib.resolve(binding.root, interface=INTERFACE, facts=facts, trace=trace)
    if plan.chain[-3:] != (binding.parent, binding.callback, binding.root):
        raise Halt("unexpected binding")

    def run(job):
        if type(job) is not dict or set(job) != {*desk.FIELDS, "passes"}:
            raise ValueError("invalid pass job")
        if job["desk"] != site:
            raise Halt("wrong desk")
        if type(job["passes"]) is not list or len(job["passes"]) > 3:
            raise ValueError("invalid cards")
        for card in job["passes"]:
            if (
                type(card) is not dict
                or set(card) != {"upfront", "fees"}
                or type(card["upfront"]) is not int
                or card["upfront"] < 0
            ):
                raise ValueError("invalid card")
            gateway.rows({"items": job["items"], "fees": card["fees"]}, "fees")
        return plan.run(deepcopy(job))

    return run


def study():
    with TemporaryDirectory() as folder:
        store = handoff.prepare(folder)
        bindings = {name: enroll(store, name) for name in ROUTES}
        lib, _ = catalog(Store(folder))
        checks = {}
        handles = {}
        calls = {}
        for name, binding in bindings.items():
            trace = []
            for site in ("red", "blue"):
                run = resolve(lib, binding, site=site, facts=gateway.TERMS, trace=trace)
                handles[name, site] = run
                job = {**passes.fixture(), "desk": site}
                table = oracle.labels(desk.issued(passes.envelope(job), desk.scenes()))
                result = run(job)
                if not passes.validate(job, table, result):
                    raise AssertionError("reopen failed")
                checks[name, site] = result
            calls[name] = [k[:10] for k in trace if k in (bridge.QUOTES, bridge.LARCH)]
            if calls[name] != [binding.parent[:10]] * 2:
                raise AssertionError("wrong provider invocation count")

        # Withdraw using a different Store from the one holding the live handles.
        catalog(Store(folder))[0].withdraw(bridge.QUOTES, "retire old synthetic quotes")
        fresh, _ = catalog(Store(folder))
        blocked = []
        for label, operation in (
            ("existing", lambda: handles["fern", "red"](passes.fixture())),
            (
                "resolve",
                lambda: resolve(
                    fresh, bindings["fern"], site="red", facts=gateway.TERMS
                ),
            ),
        ):
            try:
                operation()
            except Halt as exc:
                if str(exc) != "withdrawn capability":
                    raise
                blocked.append(label)
            else:
                raise AssertionError("retired path remained live")

        replacement = resolve(fresh, bindings["fog"], site="red", facts=gateway.TERMS)
        verified = []
        for label, run in (
            ("existing", handles["fog", "red"]),
            ("resolve", replacement),
        ):
            if run(passes.fixture()) != checks["fog", "red"]:
                raise AssertionError("separate path changed")
            verified.append(label)
        return {
            "scope": "synthetic red/blue",
            "samples_per_review": len(list(samples())),
            "reopened_verified": len(checks),
            "reopened_parent_calls": calls,
            "after_quotes_withdrawal": {
                "fern_blocked": blocked,
                "fog_verified": verified,
            },
        }


if __name__ == "__main__":
    print(json.dumps(study(), sort_keys=True))
