"""End-to-end fixture linking paging, planning, branch validation and recovery.

Two independent sources can disagree despite a strong statistical prediction.
All roles are pure local simulators. No authorization or side effects.
"""

from collections import Counter
from dataclasses import asdict, dataclass, field
from functools import cache, cached_property
from tempfile import TemporaryDirectory

from agent_core import Store, dump, sha
from frontiers.allocation.study import PROBES, Costs, Model, Planner
from frontiers.context_os import Snapshot
from frontiers.inference import Engine, Fact
from frontiers.kernel.runtime import Kernel, Rule

RULES = {name: Rule(name, (name,)) for name in PROBES}
RULES["root"] = Rule("coordinator", permits=PROBES)
ALLOW = {name: (name,) for name in PROBES}


@dataclass(frozen=True)
class Policy:
    model: Model = field(default_factory=Model)
    costs: Costs = field(default_factory=Costs)
    alternatives: tuple[Model, ...] = ()
    error_limit: float = 1.0
    gated: bool = False
    gather: bool = False

    @property
    def key(self):
        return "finite-v2/" + sha(asdict(self))

    @cached_property
    def planner(self):
        cls = GatedPlanner if self.gated else Planner
        return cls(
            self.model,
            self.costs,
            alternatives=self.alternatives,
            error_limit=self.error_limit,
        )


DEFAULT = Policy()


def snapshot(**kwargs):
    values = {name: "0" for name in PROBES}
    values.update(stamp="1", private="do-not-forward")
    return Snapshot("lab", "case", {**values, **kwargs})


@cache
def _evidence(items):
    history = dict(items)
    if "stamp" not in history:
        return "unknown"
    pair = ("policy", "observed") if history["stamp"] else ("report", "review")
    if not set(pair) <= history.keys():
        return "unknown"
    # The risk forecast only orders experiments. It is not release authority.
    # Matching scope permits the pair. Without it, reports refer to two
    # possible interpretations. Never combine a half-proof from each.
    if history["stamp"]:
        facts = [
            Fact("pair", "bad" if history["policy"] != history["observed"] else "!bad")
        ]
    else:
        facts = [
            Fact(k, "bad" if history[k] else "!bad", (k,)) for k in ("report", "review")
        ]
    engine = Engine(facts, [], worlds=("report", "review"))
    engine.update(add=[f.key for f in facts])
    return engine.verdict("bad")


def justified(verdict):
    return {"supported": "block", "refuted": "clear"}.get(verdict, "review")


class GatedPlanner(Planner):
    """A stop without the evidence needed for an action incurs review cost."""

    def _decision(self, state):
        risk, decision = super()._decision(state)
        if decision == "review":
            return risk, decision
        items = tuple((k, v) for k, v in zip(PROBES, state, strict=True) if v != -1)
        if decision != justified(_evidence(items)):
            return self.costs.review, "review"
        return risk, decision


def evaluate(history, policy=DEFAULT):
    if len(history) > 3:
        raise ValueError("read limit exceeded")
    plan = policy.planner
    recommended = plan.recommend(history, 3 - len(history), depth=3)
    key = recommended["next"]
    if key:
        if policy.gather and len(history) < 2:
            # Only combine reads when both outcomes of the first observation
            # lead to the SAME second request. No speculative extra read.
            following = {
                plan.recommend({**history, key: bit}, 2 - len(history), depth=3)["next"]
                for bit in (0, 1)
            }
            if len(following) == 1 and None not in following:
                return {"need": [key, following.pop()]}
        return {"need": [key]}
    verdict = _evidence(tuple(sorted(history.items())))
    decision = justified(verdict)
    if recommended["stop"] != decision:
        decision = "review"
    return {
        "answer": {
            "proposal": decision,
            "evidence": verdict,
            "statistical": recommended["stop"],
        }
    }


def work(name, packet, policy=DEFAULT):
    if name == "root":
        return evaluate(packet["answers"], policy)
    return {"answer": int(packet["context"][name])}


def verify(name, packet, answer, policy=DEFAULT):
    # This finite fixture can recompute the proposed answer. A real host
    # must supply its own independent evidence, e.g. a test or human review.
    return dump(work(name, packet, policy)) == dump({"answer": answer})


def open_run(store, batch="trial", policy=DEFAULT):
    return Kernel(
        store,
        batch,
        RULES,
        lambda n, p, a: verify(n, p, a, policy),
        policy=policy.key,
        cap=50,
    )


def drive(kernel, *, reopen=False, policy=DEFAULT):
    order = []
    for _ in range(20):
        state = kernel.inspect()
        if state["state"] != "open":
            return order, state
        name = state["ready"][0]
        turn = kernel.claim(RULES[name].role, name)
        if turn is None:
            return order, kernel.inspect()
        order.append(name)
        if reopen:
            kernel = open_run(Store(kernel.store.root), kernel.batch, policy)
        kernel.settle(turn, work(name, turn.packet, policy))
    raise RuntimeError("no termination")


def demo():
    with TemporaryDirectory() as folder:
        k = open_run(Store(folder))
        k.install(snapshot(), ALLOW, previous=0)
        result = {}
        order, state = drive(k, reopen=True)
        result["initial"] = (order, state)
        for title, doc in [
            ("flip_one", snapshot(observed="1")),
            ("new_branch", snapshot(stamp="0", report="1")),
            ("dormant", snapshot(stamp="0", report="1", policy="1")),
        ]:
            changed = k.install(doc, ALLOW, previous=k.inspect()["epoch"])
            order, state = drive(k, reopen=True)
            result[title] = (changed, order, state)
        return result


def enumerate_paths():
    """Enumerate unique observations once and compare with a clean replay."""
    totals = Counter()

    @cache
    def direct(bits):
        data = dict(zip(PROBES, bits, strict=True))
        history = {}
        for _ in range(4):
            result = evaluate(history)
            if "answer" in result:
                return result["answer"]
            key = result["need"][0]
            history[key] = data[key]
        raise RuntimeError("missed stop")

    with TemporaryDirectory() as path:
        store = Store(path)
        by_bits = {}
        for bad, bits, prob in Model().worlds():
            if bits not in by_bits:
                k = open_run(store, "case_" + str(len(by_bits)))
                doc = snapshot(**{n: str(b) for n, b in zip(PROBES, bits, strict=True)})
                k.install(doc, ALLOW, previous=0)
                order, state = drive(k, reopen=True)
                row = state["proposal"]
                if (
                    row != direct(bits)
                    or state["held"]
                    or state["pending"]
                    or state["used"] != len(order)
                ):
                    raise AssertionError((order, state))
                by_bits[bits] = row
                totals["runs"] += 1
                totals["calls"] += len(order)
            row = by_bits[bits]
            totals["worlds"] += 1
            for key in ("proposal", "statistical"):
                answer = row[key]
                totals[key + "_review"] += prob * (answer == "review")
                totals[key + "_miss"] += prob * (answer == "clear" and bad == 1)
                totals[key + "_false_block"] += prob * (answer == "block" and bad == 0)
            totals["disagreement"] += prob * (row["evidence"] == "conflict")
    return {k: round(v, 9) for k, v in totals.items()}


if __name__ == "__main__":
    import json

    print(json.dumps({"demo": demo(), "trials": enumerate_paths()}, indent=2))
