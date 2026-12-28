"""A trusted single-writer local experiment. No separate workflow database.

Replay settled receipts against a versioned question. A provider's completion
is never interpreted directly as application acceptance. The verifier is
deterministic application code, not a prompt supplied by the worker.
"""

import json
from dataclasses import dataclass
from tempfile import TemporaryDirectory

from agent_core import Store, dump, sha
from research.experiments import authentic, bounds, check_program, matches, propose


@dataclass(frozen=True)
class Request:
    why: str
    expected: str
    context: dict


@dataclass(frozen=True)
class Finding:
    outcome: str
    evidence: dict


class LocalStudy:
    """One immutable problem per batch. Explicitly serial, trusted host only."""

    def __init__(self, store, batch, problem, budget=5000):
        self.store = store
        self.batch = batch
        self.problem = problem
        self.spec = {
            "roles": {"investigate": "local"},
            "concurrency": 1,
            "timeout": 60,
            "budget": budget,
            "unit": "synthetic characters",
            "contract": problem.contract,
        }
        store.create(batch, self.spec)
        if store.get(batch)["state"] == "planned":
            store.change(batch, "start")

    def view(self):
        # Rebuild on demand. No stale success flag to synchronize with costs.
        with self.store.tx() as db:
            calls = db.execute(
                "SELECT attempt,request,digest,receipt,state,page,model FROM calls WHERE batch=? ORDER BY page",
                (self.batch,),
            ).fetchall()
            job = db.execute(
                "SELECT * FROM batches WHERE id=?", (self.batch,)
            ).fetchone()
        if dump(self.problem.contract) != dump(self.spec["contract"]) or job[
            "spec"
        ] != dump(self.spec):
            raise ValueError("scope changed")
        facts = []
        trace = []
        for i, row in enumerate(calls):
            if row["state"] != "done":
                return "unsettled", trace
            req = json.loads(row["request"])
            receipt = json.loads(row["receipt"])
            body = receipt["body"]
            if not (
                i == row["page"] == req["page"]
                and sha(req) == row["digest"] == body["input"]
                and req["contract"] == sha(self.spec["contract"])
                and body["model"] == row["model"] == "local"
                and body["attempt"] == row["attempt"]
                and sha(body) == receipt["digest"]
            ):
                raise ValueError("inconsistent record")
            plan = self.problem.plan(facts)
            if not plan or dump(self.packet(i, plan)) != dump(req):
                raise ValueError("decision history drift")
            finding = self.problem.check(plan.context, body["output"])
            facts.append(finding)
            trace.append(
                {
                    "attempt": row["attempt"],
                    "why": req["why"],
                    "expected": req["expected"],
                    "input": body["input"],
                    "cost": body["cost"],
                    "finding": finding,
                }
            )
        if sum(x["cost"] for x in trace) != job["used"] or job["held"]:
            raise ValueError("cost mismatch")
        outcome = self.problem.decide(facts)
        if job["state"] != "running":
            return "execution_" + job["state"], trace
        return outcome, trace

    def packet(self, i, plan):
        return {
            "stage": "investigate",
            "slot": "subject",
            "page": i,
            "revision": 0,
            "contract": sha(self.spec["contract"]),
            "why": plan.why,
            "expected": plan.expected,
            "context": plan.context,
        }

    def step(self, worker):
        status, trace = self.view()
        if status != "open":
            return status
        plan = self.problem.plan([evt["finding"] for evt in trace])
        if not plan:
            return "review"
        req = self.packet(len(trace), plan)
        reserve = len(dump(plan.context)) + 128
        attempt, _ = self.store.claim(self.batch, self.spec, req, "local", reserve)
        if not attempt:
            return self.view()[0]
        output = worker(json.loads(dump(plan.context)))
        cost = len(dump(plan.context)) + len(dump(output))
        # These local calls consume no provider tokens. Store receipts before
        # business validation so a rejected answer cannot erase its cost.
        self.store.settle(
            self.batch,
            attempt,
            {
                "attempt": attempt,
                "input": sha(req),
                "model": "local",
                "output": output,
                "cost": cost,
                "input_tokens": 0,
                "output_tokens": 0,
            },
        )
        return self.view()[0]


@dataclass(frozen=True)
class Synthesis:
    target: int

    def __post_init__(self):
        if type(self.target) is not int or not 1 <= self.target <= 128:
            raise ValueError("unsupported target")

    @property
    def contract(self):
        return {"rule": "threshold-v1", "test_suite": sha(self.target)}

    def plan(self, facts):
        if self.decide(facts) != "open":
            return None
        tests = [f.evidence["test"] for f in facts]
        return Request(
            "repair against all previous counterexamples",
            "pass or shrink feasible interval",
            {"range": bounds(tests)},
        )

    def check(self, context, answer):
        if (
            type(answer) is not int
            or not context["range"][0] <= answer <= context["range"][1]
        ):
            return Finding("invalid", {})
        test = check_program(self.target, answer)
        if test is None:
            return Finding("verified", {"program": answer})
        return Finding("counterexample", {"test": test})

    def decide(self, facts):
        if not facts or facts[-1].outcome == "counterexample":
            return "open"
        return "accepted" if facts[-1].outcome == "verified" else "review"


@dataclass(frozen=True)
class Comparison:
    query: str
    rows: tuple
    expected: int
    digests: tuple

    @property
    def contract(self):
        return {
            "rule": "three-fields-v1",
            "query": self.query,
            "scope": sha(self.digests),
            "manifest": sha(self.rows),
            "expected": self.expected,
        }

    def plan(self, facts):
        if self.decide(facts) != "open":
            return None
        start = 8 * len(facts)
        return Request(
            "compare previously unseen rows",
            "witness or extend coverage",
            {"query": self.query, "rows": self.rows[start : start + 8]},
        )

    def check(self, context, answer):
        correct = matches(context["query"], context["rows"])
        if dump(answer) != dump(correct):
            return Finding("invalid", {})
        if correct:
            return Finding("witness", {"ids": correct})
        return Finding("excluded", {"ids": [idx for idx, _ in context["rows"]]})

    def decide(self, facts):
        if not authentic(self.rows, self.expected, self.digests) or any(
            x.outcome == "invalid" for x in facts
        ):
            return "review"
        if any(x.outcome == "witness" for x in facts):
            return "duplicate"
        covered = {i for x in facts for i in x.evidence["ids"]}
        if 8 * len(facts) < len(self.rows):
            return "open"
        if len(self.rows) == self.expected and covered == set(range(self.expected)):
            return "clear"
        return "review"


if __name__ == "__main__":
    with TemporaryDirectory() as root:
        for _ in range(10):
            study = LocalStudy(Store(root), "example", Synthesis(93))
            state = study.step(propose)
            _, history = study.view()
            print(state, history[-1]["finding"], "cost", history[-1]["cost"])
            if state != "open":
                break
