"""Can a hot worker become a local program? Finite deterministic controls only."""

import json
from collections import Counter
from dataclasses import dataclass, replace
from itertools import product


@dataclass(frozen=True)
class Task:
    object: str
    action: str
    wet: bool
    fragile: bool
    note: str = ""


OBJECTS = ("paper", "glass", "metal", "wood")
ACTIONS = ("mark", "rinse", "sort", "wrap")
DOMAIN = tuple(
    Task(x, a, w, f)
    for f, x, a, w in product((False, True), OBJECTS, ACTIONS, (False, True))
)
HOT = DOMAIN[:32]


def closed(t):
    # An unrecognized field, note, or type must leave the program.
    return (
        type(t) is Task
        and type(t.object) is str
        and t.object in OBJECTS
        and type(t.action) is str
        and t.action in ACTIONS
        and type(t.fragile) is bool
        and type(t.wet) is bool
        and type(t.note) is str
        and not t.note
    )


def reference(version, t):
    """Independent, synthetic review routing. Unknown free text requires review."""
    if version not in ("v1", "v2", "v3"):
        raise ValueError("unknown reference version")
    if not closed(t):
        return True
    if t.wet and t.object == "paper":
        return True
    if not t.fragile:
        return False
    if t.action == "rinse" or (version != "v1" and t.object == "glass"):
        return True
    return version == "v3" and t.action == "sort" and t.object == "wood" and not t.wet


def proposal(mask, t):
    features = (
        t.object == "paper" and t.wet,
        t.fragile and t.action == "rinse",
        t.fragile and t.object == "glass",
    )
    return any(flag and mask & (1 << i) for i, flag in enumerate(features))


def fit(examples):
    for mask in sorted(range(8), key=int.bit_count):
        if all(proposal(mask, t) == label for t, label in examples.items()):
            return mask
    return None


def compile_rule(oracle, observations, stats):
    """Return a validated candidate or abstain if the tiny DSL cannot fit."""
    examples = dict(observations)
    while (mask := fit(examples)) is not None:
        for t in DOMAIN:
            stats["pairs_checked"] += 1
            label = oracle(t)
            if proposal(mask, t) != label:
                examples[t] = label
                stats["counterexamples"] += 1
                break
        else:
            return mask
    return None


class Runner:
    """A trace compiler under an immutable schema and an externally supplied epoch."""

    def __init__(self, mode, audit=0):
        if mode not in ("all", "cache", "historical", "verified"):
            raise ValueError(mode)
        if type(audit) is not int or audit < 0:
            raise ValueError("invalid audit period")
        self.mode = mode
        self.audit = audit
        self.epoch = None
        self.stats = Counter()
        self.memo = {}
        self.program = None
        self.retired = False

    def decide(self, t, epoch, actual):
        if not epoch:
            raise ValueError("missing policy identity")
        if epoch != self.epoch:
            self.memo.clear()
            self.program = None
            self.retired = False
            self.epoch = epoch
            self.stats["epochs"] += 1

        def slow(item):
            self.stats["reference_calls"] += 1
            return reference(actual, item)

        def remember(item):
            if item not in self.memo:
                self.memo[item] = slow(item)
            return self.memo[item]

        if self.mode == "all" or self.retired or not closed(t):
            return slow(t)
        if self.mode == "cache":
            return remember(t)
        if self.program is None:
            result = remember(t)
            if len(self.memo) >= 32:
                if self.mode == "historical":
                    self.program = fit(self.memo)
                else:
                    self.program = compile_rule(remember, self.memo, self.stats)
                self.retired = self.program is None
                self.memo.clear()
            return result
        self.stats["fast"] += 1
        candidate = proposal(self.program, t)
        if self.audit and self.stats["fast"] % self.audit == 0:
            checked = slow(t)
            if candidate != checked:
                self.stats["trips"] += 1
                self.retired = True
                self.program = None
            return checked
        return candidate


def run(trace, mode, audit=0):
    host = Runner(mode, audit)
    for epoch, actual, item in trace:
        decision = host.decide(item, epoch, actual)
        host.stats["requests"] += 1
        # Labels used for independent scoring are not shown to the worker.
        host.stats["wrong"] += int(decision != reference(actual, item))
    return dict(host.stats)


def epoch(version, cycles):
    return [
        (version, version, t)
        for t in HOT + DOMAIN * cycles + (replace(DOMAIN[0], note="unmodeled"),)
    ]


def study():
    main = epoch("v1", 8) + epoch("v2", 8)
    # The host conceals a version change. Repeated disagreements are adversarial.
    drift = [("v1", "v1", t) for t in HOT] + [
        ("v1", "v2", Task("glass", "wrap", False, True))
    ] * 32
    alias = drift[:32] + [
        ("v1", "v2", HOT[0]) if k % 8 == 0 else drift[-1] for k in range(1, 33)
    ]
    return {
        "periodic_blind_spot": run(alias, "verified", 8),
        "steady": {m: run(main, m) for m in ("all", "cache", "historical", "verified")},
        "cold": {m: run(epoch("v1", 0), m) for m in ("all", "cache", "verified")},
        "unsupported": run(epoch("v3", 1), "verified"),
        "unannounced_drift": {str(a): run(drift, "verified", a) for a in (0, 8, 1)},
    }


if __name__ == "__main__":
    print(json.dumps(study(), indent=2, sort_keys=True))
