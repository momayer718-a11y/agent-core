"""Paired finite-world experiments on the information available to workers.

All actors are deterministic Python functions. Ground truth stays with the
verifier or scorer. Token counts describe serialized messages, not billing.
"""

from collections import Counter
from collections.abc import Callable
from dataclasses import asdict, dataclass, field
from functools import lru_cache
from random import Random

from agent_core import dump, sha

Meter = Callable[[str], int]


@dataclass(frozen=True)
class Exchange:
    purpose: str
    context: dict
    output: dict
    observation: dict
    effect: str


@dataclass
class Trial:
    exchanges: list[Exchange] = field(default_factory=list)
    result: str = "pending"

    def metrics(self, meter: Meter):
        incoming = [meter(dump(x.context)) for x in self.exchanges]
        outgoing = [meter(dump(x.output)) for x in self.exchanges]
        return Counter(
            trials=1,
            calls=len(incoming),
            input=sum(incoming),
            output=sum(outgoing),
            **{self.result: 1},
            **Counter(x.effect for x in self.exchanges),
        )


def meter_for(name):
    if name == "chars":
        return len
    if name != "o200k_base":
        raise ValueError(name)
    import tiktoken

    return _token_meter(tiktoken.get_encoding(name))


def _token_meter(encoding):
    @lru_cache(maxsize=8192)
    def count(s):
        return len(encoding.encode_ordinary(s))

    return count


# Synthesize the program x >= t on integers 0..128, with t in 1..128.
# The worker never sees t. A failing test supplies one labeled input.
REPAIR = ("repeat", "explore", "last", "history", "bounds")
SIZE = 128


def bounds(checks):
    lo, hi = 1, SIZE
    for x, label in checks:
        if label:
            hi = min(hi, x)
        else:
            lo = max(lo, x + 1)
    if lo > hi:
        raise ValueError("conflicting evidence")
    return lo, hi


def propose(context, sample=None):
    if sample is not None:
        return sample
    lo, hi = context["range"] if "range" in context else bounds(context["tests"])
    return (lo + hi) // 2


def check_program(t, candidate):
    # Exhaustive verifier. Return a failing input closest to the proposed boundary.
    failed = [x for x in range(SIZE + 1) if (x >= candidate) != (x >= t)]
    if failed:
        x = min(failed, key=lambda x: abs(x - candidate))
        return x, x >= t
    return None


def repair(t, policy, cap=8, seed=718, *, hide=None):
    if not 1 <= t <= SIZE or policy not in REPAIR:
        raise ValueError("invalid repair case")
    if cap < 1:
        raise ValueError("positive cap required")
    trial = Trial()
    checks = []
    # A fixed sampler stream shared across all hidden targets, no label leakage.
    samples = list(range(1, SIZE + 1))
    Random(seed).shuffle(samples)
    for i in range(cap):
        context = {"goal": "Find t in 1..128 for the rule x >= t. Return t."}
        if policy == "bounds":
            context["range"] = bounds(checks)
        else:
            context["tests"] = {
                "last": checks[-1:],
                "history": checks[:],
                "repeat": [],
                "explore": [],
            }[policy]
        purpose = {
            "repeat": "retry unchanged proposal",
            "explore": "try different candidate",
        }.get(policy, "satisfy observed tests")
        answer = propose(context, samples[i % SIZE] if policy == "explore" else None)
        witness = check_program(t, answer)
        if witness is None:
            trial.result = "verified"
            observation = {"exhaustive": True}
            effect = "passed"
        else:
            before = bounds(checks)
            if i != hide:
                checks.append(witness)
            after = bounds(checks)
            observation = {"counterexample": witness, "before": before, "after": after}
            effect = "narrowed" if before != after else "no_new_constraint"
        trial.exchanges.append(
            Exchange(purpose, context, {"t": answer}, observation, effect)
        )
        if witness is None:
            break
    return trial


# Closed vocabulary surrogate for cross-shard matching. Each operation has
# two spellings. The scorer uses latent IDs, the worker sees only surface text.
WORDS = (
    ("cup", "mug"),
    ("pan", "skillet"),
    ("bottle", "flask"),
    ("box", "case"),
    ("wash", "clean"),
    ("seal", "close"),
    ("mark", "label"),
    ("fill", "load"),
    ("shelf", "rack"),
    ("table", "desk"),
    ("bag", "sack"),
    ("drawer", "tray"),
)
VOCAB = {word: k for k, pair in enumerate(WORDS) for word in pair}
MATCH = ("top", "repeat_top", "hold", "history", "pages", "full")


@dataclass(frozen=True)
class Catalog:
    query: str
    rows: tuple
    expected: int
    duplicate: bool  # scorer only
    digests: tuple

    @property
    def snapshot(self):
        return sha(self.digests)


def catalog(i, seed=718, total=32, missing=False):
    rng = Random(seed + 7919 * i)
    if total < 2:
        raise ValueError("need at least two rows")

    def sample():
        return tuple(rng.randrange(k, k + 4) for k in (0, 4, 8))

    def render(keys, spelling):
        return " ".join(WORDS[k][s] for k, s in zip(keys, spelling))

    target = sample()
    positive = i % 5 == 0
    bank = []
    while len(bank) < total - int(positive):
        key = sample()
        if key != target:
            bank.append(render(key, [rng.randrange(2) for _ in key]))
    if positive:
        bank.append(render(target, [int(i % 2 == 0)] * 3))
    rng.shuffle(bank)
    rows = list(enumerate(bank))
    query = render(target, [0] * 3)
    snap = tuple(sha(row) for row in rows)
    if missing:
        rows = rows[: -(total // 8)] if total >= 8 else rows[:-1]
    rows.sort(key=lambda row: -len(set(query.split()) & set(row[1].split())))
    return Catalog(query, tuple(rows), total, positive, snap)


def matches(query, rows):
    def canonical(text):
        return tuple(VOCAB[w] for w in text.split())

    return [idx for idx, text in rows if canonical(query) == canonical(text)]


def authentic(rows, expected, digests):
    return (
        expected > 0
        and len(digests) == expected
        and len({i for i, _ in rows}) == len(rows)
        and all(
            type(i) is int and 0 <= i < expected and sha((i, text)) == digests[i]
            for i, text in rows
        )
    )


def search(case, policy, cap=4):
    if policy not in MATCH or cap < 1:
        raise ValueError("invalid policy or cap")
    trial = Trial()
    if not authentic(case.rows, case.expected, case.digests):
        return trial
    seen = set()
    page_size = 8
    for page in range(cap):
        start = page * page_size if policy in ("pages", "history") else 0
        subset = case.rows if policy == "full" else case.rows[start : start + page_size]
        if not subset:
            break
        context = {
            "goal": "Find equivalent object, action and destination IDs.",
            "query": case.query,
            "rows": subset,
        }
        if policy == "history":
            context["prior"] = [(x.context["rows"], x.output) for x in trial.exchanges]
        found = matches(context["query"], context["rows"])
        old = len(seen)
        seen.update(idx for idx, _ in subset)
        effect = (
            "witness" if found else "coverage" if old < len(seen) else "no_new_coverage"
        )
        observation = {
            "covered": len(seen),
            "required": case.expected,
            "snapshot": case.snapshot,
        }
        trial.exchanges.append(
            Exchange(
                "find a match or rule out these rows",
                context,
                {"ids": found},
                observation,
                effect,
            )
        )
        if found:
            trial.result = "duplicate"
            break
        if seen == set(range(case.expected)):
            trial.result = "clear"
            break
        if policy in ("top", "hold", "full"):
            break
    if policy in ("top", "repeat_top") and trial.result == "pending":
        trial.result = "clear"  # unsafe baseline
    return trial


def score(case, trial):
    stats = Counter()
    if trial.result == "clear":
        if trial.exchanges[-1].observation["covered"] < case.expected:
            stats["unproven_clear"] += 1
        if case.duplicate:
            stats["missed"] += 1
    if trial.result == "duplicate" and not case.duplicate:
        stats["false_block"] += 1
    return stats


def benchmark(meter, n=1000, seed=718, missing=False):
    result = {}
    for policy in REPAIR:
        stats = Counter()
        for t in range(1, SIZE + 1):
            stats.update(repair(t, policy, seed=seed).metrics(meter))
        result["repair/" + policy] = dict(stats)
    cases = [catalog(i, seed, missing=missing) for i in range(n)]
    for policy in MATCH:
        stats = Counter()
        for case in cases:
            trial = search(case, policy)
            stats.update(trial.metrics(meter))
            stats.update(score(case, trial))
        result["search/" + policy] = dict(stats)
    return result


if __name__ == "__main__":
    import argparse
    import json

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--meter", choices=["chars", "o200k_base"], default="chars")
    parser.add_argument("--n", type=int, default=1000)
    parser.add_argument("--seed", type=int, default=718)
    parser.add_argument("--missing", action="store_true")
    parser.add_argument("--trace", type=int, help="Show one repair trajectory instead")
    args = parser.parse_args()
    counter = meter_for(args.meter)
    output = (
        asdict(repair(args.trace, "bounds"))
        if args.trace is not None
        else benchmark(counter, args.n, args.seed, args.missing)
    )
    print(json.dumps({"settings": vars(args), "results": output}, indent=2))
