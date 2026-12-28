"""Counterfactual inheritance of a frozen, previously discovered sensor."""

import json
import subprocess
import sys
from collections import Counter, defaultdict
from functools import cache
from hashlib import sha256
from itertools import product
from pathlib import Path

from invention.mission import synthesize
from invention.signal import aggregate, appeal, check_request, plan

from . import learner

WORLDS = ("stable", "regroup", "relocate")
ROWS = tuple(product(range(32), repeat=3))
INDEX = {p: i for i, p in enumerate(learner.PROFILES)}


def encode(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"))


def digest(value):
    return sha256(encode(value).encode()).hexdigest()


def operands(expr, op):
    if expr[0] == op:
        yield from operands(expr[1], op)
        yield from operands(expr[2], op)
    else:
        yield expr


def freeze():
    history = plan.archive()
    proposal, questions = check_request.petition(history, "pair", set())
    witness = proposal["witness"]
    if not check_request.confirm(witness, [*history, *questions]):
        raise AssertionError("unsupported old witness")
    _, expr = synthesize(proposal["table"], proposal["change"])
    parts = tuple(operands(expr, expr[0]))
    examples = [([plan.BITS.index(x) for x in xs], y) for xs, y in witness]

    def compile_table(program):
        evaluate, _ = aggregate.admit(program)
        return learner.signature(lambda a, b: evaluate((plan.BITS[a], plan.BITS[b])))

    # Tables, not source code. The joins between parts are absent.
    tables = sorted(map(compile_table, parts))
    versions = {
        "copy": {"whole": compile_table(expr)},
        "scratch": {},
        "parts": {"parts": tables, "restricted": True},
        "priority": {"parts": tables},
        "recheck": {"recheck": [xs for xs, _ in examples]},
        "stale": {"stale": examples},
    }
    frozen = {key: encode(v) for key, v in versions.items()}
    return frozen, {
        "old_trace_sha256": digest([history, questions]),
        "source": "invention.mission.synthesize / pair",
        "expression": expr,
        "witness": examples,
        "old_consultations": len(questions),
        "memory_sha256": {key: digest(v) for key, v in versions.items()},
    }


def desk(xs, world, veto=None):
    if world not in WORLDS:
        raise ValueError("unknown regime")
    flags = [plan.BITS[i] for i in xs]
    if world == "relocate":
        # The template and ticket-number columns trade roles.
        flags = [(a, d, c, b, e) for a, b, c, d, e in flags]
    if veto is not None and len(xs) == 3:
        differing = [
            1 << (4 - i) for i, col in enumerate(zip(*flags)) if len(set(col)) > 1
        ]
        if differing == [veto]:
            return False
    law = "both" if world == "regroup" else "pair"
    return not check_request.consultation(*appeal.example(*flags), law)


def train(memory, world):
    """Fresh process. No target identity, prior dialogue, or holdout input."""
    cmd = [sys.executable, "-I", "-B", str(Path(learner.__file__).resolve())]
    log = []
    with subprocess.Popen(
        cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True
    ) as worker:
        try:
            print(memory, file=worker.stdin, flush=True)
            while True:
                event = json.loads(worker.stdout.readline())
                if "commit" in event:
                    break
                xs = event["ask"]
                if (
                    len(log) >= len(learner.PROFILES) + 5
                    or len(xs) not in (1, 2)
                    or any(type(i) is not int or i not in range(32) for i in xs)
                ):
                    raise ValueError("out-of-scope consultation")
                answer = desk(xs, world)
                log.append((xs, answer))
                print(json.dumps(answer), file=worker.stdin, flush=True)
            worker.stdin.close()
            if worker.wait(timeout=5) or worker.stdout.read():
                raise RuntimeError("worker failed or produced a second commitment")
        finally:
            if worker.poll() is None:
                worker.kill()
    return event["commit"], log


def judge(xs, world):
    """Second implementation on integer messages. True means a valid response."""
    if world not in WORLDS:
        raise ValueError("unknown regime")
    signed = any(x & 1 for x in xs)
    link = len({x & 4 for x in xs}) > 1
    other = 8 if world == "relocate" else 2
    changed = len({x & other for x in xs}) > 1
    return signed or ((link and changed) if world == "regroup" else (link or changed))


def observed(row):
    a, b, c = row
    return INDEX[a & b & c, a | b | c]


def predict(model, index):
    if model["yes"] & (1 << index):
        return True
    if model["no"] & (1 << index):
        return False
    return None


def tally(pairs):
    counts = Counter(
        "unknown" if p is None else "right" if p == y else "wrong" for p, y in pairs
    )
    return {k: counts[k] for k in ("right", "wrong", "unknown")}


def evaluate(stages, truth):
    scores = {}
    for key, model in stages.items():
        if model["yes"] & model["no"] or (model["yes"] | model["no"]) > learner.ALL:
            raise AssertionError("invalid commitment")
        predictions = [predict(model, i) for i in COLUMNS]
        scores[key] = {
            "calls": model["calls"],
            "left": model["left"],
            **tally(zip(predictions, truth, strict=True)),
        }
        if key == "end" and scores[key]["wrong"]:
            scores[key]["first_error"] = next(
                {"row": row, "predicted": p, "expected": y}
                for row, p, y in zip(ROWS, predictions, truth, strict=True)
                if p is not None and p != y
            )
    return scores


COLUMNS = tuple(map(observed, ROWS))


def missing(model, truth):
    # Withhold stamp at execution. Enumerate all possible stamp-column states.
    by_visible = defaultdict(Counter)
    strict, filled = [], []
    for row, y in zip(ROWS, truth, strict=True):
        visible = tuple(x & ~1 for x in row)
        by_visible[visible][y] += 1
        a, b = learner.PROFILES[observed(visible)]
        votes = {
            predict(model, INDEX[a | lo, b | hi]) for lo, hi in ((0, 0), (0, 1), (1, 1))
        }
        strict.append((next(iter(votes)) if len(votes) == 1 else None, y))
        filled.append((predict(model, INDEX[a, b]), y))
    return {
        "forced_error_floor": sum(min(c[True], c[False]) for c in by_visible.values()),
        "complete_only_if_unanimous": tally(strict),
        "default_false": tally(filled),
    }


def drift(row, mask):
    # Three retries with exactly one differing column lose the exemption.
    a, b, c = row
    return ((a ^ b) | (b ^ c)) == mask


def invisible(models, witness, truth):
    # Every one- and two-message question is identical in the six regimes.
    # Apply the same precommitted models; do not count these as new training runs.
    masks = [16, 8, 4, 2, 1]
    edits = {xs[0] ^ xs[1] for xs, _ in witness if len(xs) == 2 and xs[0] != xs[1]}
    (edit,) = edits
    common = [
        all(predict(m, i) == y for m in models.values())
        for i, y in zip(COLUMNS, truth, strict=True)
    ]
    result = {}
    for mask in masks:
        changed = [
            i
            for i, (row, y) in enumerate(zip(ROWS, truth, strict=True))
            if y and drift(row, mask)
        ]
        for n in (1, 2):
            if any(
                desk(xs, "stable", mask) != judge(xs, "stable")
                for xs in product(range(32), repeat=n)
            ):
                raise AssertionError("observable drift at training time")
        if any(
            desk(row, "stable", mask) != (y and not drift(row, mask))
            for row, y in zip(ROWS, truth, strict=True)
        ):
            raise AssertionError("silent-change graders disagree")
        probes = {}
        for name, deltas in (
            ("repeat", [0] * 32),
            ("witness_edit", [edit] * 32),
            ("rotate", [masks[i % len(masks)] for i in range(32)]),
        ):
            queries = [(x, x, x ^ d) for x, d in enumerate(deltas)]
            probes[name] = sum(
                desk(r, "stable", mask) != predict(models["copy"], observed(r))
                for r in queries
            )
        result[str(mask)] = {
            "changed": len(changed),
            "all_wrong": sum(common[i] for i in changed),
            "first": ROWS[changed[0]],
            "detected_of_32": probes,
        }
    return {
        "retained_edit": edit,
        "by_changed_bit": result,
        "identical_short_questions_per_regime": 32 + 32**2,
    }


def sensitivity(memories):
    """Exact diagnostic over all expressible goals; no new holdout estimate."""
    # Reuse only the choice of query for an identical pair of candidate sets.
    choose = cache(learner.split)
    targets = sorted(learner.language(tuple(learner.atoms())))
    stats = {}
    cold = {}
    for name in ["scratch", *(k for k in memories if k != "scratch")]:
        counts = Counter()
        calls = []
        for target in targets:

            def reply(xs, t=target):
                return bool(t & (1 << learner.column(xs)))

            m = learner.learn(json.loads(memories[name]), reply, choose)["end"]
            n = m["calls"]
            if name == "scratch":
                cold[target] = n
            calls.append(n)
            if not m["left"]:
                counts["refused"] += 1
            elif m["left"] != 1:
                raise AssertionError("unfinished diagnostic")
            elif m["yes"] != target:
                counts["wrong_unique"] += 1
            else:
                counts["exact"] += 1
                counts["fewer_when_exact"] += n < cold[target]
                counts["more_when_exact"] += n > cold[target]
        stats[name] = {
            **{
                k: counts[k]
                for k in (
                    "exact",
                    "wrong_unique",
                    "refused",
                    "fewer_when_exact",
                    "more_when_exact",
                )
            },
            "total_questions": sum(calls),
            "max_questions": max(calls),
        }
    return stats


def run():
    memories, source = freeze()
    trials = {
        w: {name: train(artifact, w) for name, artifact in memories.items()}
        for w in WORLDS
    }
    scores = {}
    for w, trials_here in trials.items():
        truth = [judge(xs, w) for xs in ROWS]
        if any(desk(xs, w) != y for xs, y in zip(ROWS, truth, strict=True)):
            raise AssertionError("independent grade disagrees")
        scores[w] = {}
        for name, (stages, log) in trials_here.items():
            if any(judge(xs, w) != y for xs, y in log):
                raise AssertionError("training label disagrees")
            scores[w][name] = {
                "scores": evaluate(stages, truth),
                "trace_sha256": digest([log, stages]),
            }
    stable = {name: s["end"] for name, (s, _) in trials["stable"].items()}
    truth = [judge(xs, "stable") for xs in ROWS]
    return {
        "source": source,
        "triples_per_regime": len(ROWS),
        "language_size": len(learner.language(tuple(learner.atoms()))),
        "trials": scores,
        "within_language": sensitivity(memories),
        "stamp_withdrawn": missing(stable["copy"], truth),
        "silent_changes": invisible(stable, source["witness"], truth),
    }


if __name__ == "__main__":
    print(json.dumps(run(), sort_keys=True, indent=2))
