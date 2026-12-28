"""One small goal, two independent proposals and a live counterexample."""

import json
from dataclasses import asdict
from pathlib import Path
from tempfile import TemporaryDirectory

from agent_core import Store, sha

from . import baseline, lookahead, proof, trial
from .host import Contract, Workspace
from .learn import fit
from .methods import oak
from .theatre import World


def version(*modules):
    return sha(
        [Path(module.__file__).read_text(encoding="utf-8") for module in modules]
    )


def contract(items, *, allowance=300, advance=True, share=True):
    return Contract(
        "找齐本场的全部最小冲突组合",
        "rehearsal-01",
        sha({"items": items, "edition": 1}),
        "local-investigator",
        1,
        "stable-monotone-v1/" + version(proof, trial),
        "rehearse",
        allowance,
        share,
        advance,
    )


class Rehearsal:
    """Domain adapter. The solver receives only labels and a bounded ask function."""

    def __init__(self, workspace, items, sensor):
        self.space = workspace
        self.items = items
        self.sensor = sensor
        self.full = (1 << len(items)) - 1
        self.stamp = workspace.contract
        if self.stamp != contract(
            items,
            allowance=self.stamp.allowance,
            share=self.stamp.share_observations,
            advance=self.stamp.advance,
        ):
            raise ValueError("wrong rehearsal, authority or source")

    def observe(self, method, qs):
        if not 1 <= len(qs) <= 32 or any(
            type(x) is not int or not 0 <= x <= self.full for x in qs
        ):
            raise ValueError("out of scope")

        def read(query):
            ys = list(self.sensor(tuple(query)))
            if len(ys) != len(qs) or any(type(y) is not bool for y in ys):
                raise ValueError("bad sensor")
            return ys

        return self.space.observe(method, list(qs), len(qs), read)

    def attempt(self, name, method_version, program, rule=None):
        identity = self.space.offer(
            name, method_version, {"predict": None if rule is None else rule.conditions}
        )
        refs = []

        def reader(questions):
            key, answers = self.observe(identity, questions)
            refs.append(key)
            return answers

        log = trial.Record(self.items, reader, self.stamp.allowance)
        if rule is not None:
            program = lookahead.compile_method(
                program, rule, {}, advance_allowed=self.stamp.advance
            )
        answer = program(self.items, log.ask)
        if log.fault is not None:
            raise log.fault
        hypothesis = trial.proposal(answer, log.index)

        def review():
            return asdict(proof.check(self.full, hypothesis, log.rows))

        result = self.space.assess(identity, hypothesis, refs, review)
        return {
            "method": name,
            "claims": list(hypothesis),
            "calls": len(refs),
            "probes": len(log.rows),
            **result,
        }

    def challenge(self, result):
        if result["state"] != "unknown" or result["gap"] is None:
            raise ValueError("no witness to ask about")
        q = result["gap"]
        method = self.space.offer("test-gap-" + sha(result), "ask-witness-1", result)
        _, answer = self.observe(method, (q,))
        implied = any(proof.included(x, q) for x in result["claims"])
        return {
            "asks": q,
            "predicts": implied,
            "actual": answer[0],
            "refuted": implied != answer[0],
        }


def example():
    w = World("rehearsal", tuple("ABCDEFGH"), (7, 24))
    scope = contract(w.items)
    rule, training = fit()
    new_method = version(oak, lookahead)
    calls = []

    def read(q):
        calls.append(q)
        return w.read(q)

    with TemporaryDirectory() as folder:

        def reopen():
            space = Workspace(Store(folder), "demo", scope, lambda: scope)
            return Rehearsal(space, w.items, read)

        app = reopen()
        draft = app.attempt("pairs", version(baseline), baseline.pairs)
        counter = app.challenge(draft)
        second = reopen()
        final = second.attempt("new-plan", new_method, oak.solve, rule)
        before = len(calls)
        replay = reopen().attempt("new-plan", new_method, oak.solve, rule)
        if replay != final or len(calls) != before:
            raise AssertionError("nonrepeatable review")
        book = second.space.store.get("demo")
        return {
            "draft": draft,
            "challenge": counter,
            "revised": final,
            "rule": rule.conditions,
            "training_candidates": training["candidates"],
            "physical_batches": before,
            "charged": book["used"],
            "held": book["held"],
            "extra_batches_after_reopen": len(calls) - before,
        }


if __name__ == "__main__":
    print(json.dumps(example(), ensure_ascii=False, sort_keys=True, indent=2))
