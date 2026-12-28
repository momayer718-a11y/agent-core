"""A narrow goal-driven extension to the existing local ledger.

Trusted, deterministic methods. Scopes and code identity are supplied by the
host, never by a worker. No model calls, untrusted code loading or real effects.
"""

import json
from dataclasses import asdict, dataclass

from agent_core import Halt, Store, dump, sha


@dataclass(frozen=True)
class Contract:
    goal: str
    subject: str
    snapshot: str
    principal: str
    epoch: int
    criterion: str
    operation: str
    allowance: int
    share_observations: bool = False
    advance: bool = False


class Stale(Halt):
    pass


class Workspace:
    """The contract is fixed. Methods, intermediate questions and order are not."""

    def __init__(self, store: Store, batch: str, contract: Contract, live):
        self.store = store
        self.batch = batch
        self.contract = contract
        self.live = live
        self.admitted = {}
        self._current()
        if (
            not all(
                type(v) is str and v.strip()
                for v in (
                    contract.goal,
                    contract.subject,
                    contract.snapshot,
                    contract.principal,
                    contract.criterion,
                    contract.operation,
                )
            )
            or type(contract.share_observations) is not bool
            or type(contract.advance) is not bool
            or type(contract.epoch) is not int
            or contract.epoch < 1
        ):
            raise ValueError("missing contract")
        self.spec = {
            "contract": asdict(contract),
            "roles": {"offer": "inventor", "observe": "sensor", "verify": "assessor"},
            "budget": contract.allowance,
            "concurrency": 1,
            "timeout": 60,
        }
        store.create(batch, self.spec)
        if store.get(batch)["state"] == "planned":
            store.change(batch, "start")

    def _current(self):
        if self.live() != self.contract:
            raise Stale("scope, criterion or snapshot changed")

    def _entry(self, stage, key, question, cost, perform):
        self._current()
        request = {
            "stage": stage,
            "slot": key,
            "revision": self.contract.epoch,
            "page": 0,
            "contract": sha(self.spec),
            "question": question,
        }
        digest = sha(request)
        attempt, old = self.store.claim(self.batch, self.spec, request, "local", cost)
        if not attempt:
            if old is None:
                raise Halt("allowance exhausted")
            if old["input"] != digest or sha(old["question"]) != sha(question):
                raise Halt("cached question mismatch")
            answer = old["answer"]
        else:
            # Persist even when the lease expires during a real observation.
            # Never deliver it or let it support the old conclusion after expiry.
            answer = perform()
            if sha(request) != digest:
                raise Halt("changed while executing")
            output = {"question": question, "input": digest, "answer": answer}
            body = {
                "model": "local",
                "attempt": attempt,
                "input": digest,
                "cost": cost,
                "input_tokens": 0,
                "output_tokens": 0,
                "output": output,
            }
            self.store.settle(self.batch, attempt, body)
        self._current()
        return json.loads(dump(answer))

    def offer(self, name, version, parameters):
        # A new immutable method identity can arrive *after* the goal is open.
        # A name cannot subsequently be silently rebound to a new version.
        description = {
            "name": name,
            "implementation": version,
            "parameters": parameters,
        }
        dump(description)
        if not name or not version:
            raise ValueError("missing artifact identity")
        key = self._entry("offer", sha(name), description, 0, lambda: sha(description))
        self.admitted.setdefault(key, set())
        return key

    def observe(self, method, query, cost, sensor):
        if method not in self.admitted:
            raise Halt("unregistered method")
        request = {
            "operation": self.contract.operation,
            "query": query,
            "scope": "shared" if self.contract.share_observations else method,
            "cost": cost,
        }
        key = sha(request)
        answer = self._entry("observe", key, request, cost, lambda: sensor(query))
        self.admitted[method].add(key)
        return key, answer

    def assess(self, method, proposed, refs, review):
        if method not in self.admitted or not set(refs) <= self.admitted[method]:
            raise Halt("unobserved reference")
        # Only the trusted domain adapter constructs the replay and the review.
        request = {
            "method": method,
            "candidate": proposed,
            "observations": refs,
            "criterion": self.contract.criterion,
        }
        result = self._entry("verify", method, request, 0, review)
        if result != review():
            raise Halt("review no longer agrees with recorded evidence")
        self._current()
        return result
