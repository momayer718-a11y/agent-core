"""Can we reuse 'not found' across changes? One finite, exact predicate only.

The host receives a trusted complete manifest and range metadata. The workload
counts subsequent partition opens only. Producing the manifest and the initial
full search are excluded. No record is assumed absent merely because it is
not visible to this reviewer.
"""

import json
from collections import Counter
from dataclasses import dataclass, replace

from agent_core import sha


@dataclass(frozen=True)
class Part:
    name: str
    rows: tuple[int, ...]
    version: str
    low: int
    high: int

    @classmethod
    def make(cls, name, rows):
        rows = tuple(rows)
        return cls(name, rows, sha(rows), min(rows), max(rows))


@dataclass(frozen=True)
class Query:
    key: int
    tolerance: int = 0
    workspace: str = "local"
    epoch: int = 1
    authorized: bool = True
    complete: bool = True


def check(q, parts, mode, negative=None):
    """The caller only stores negatives. Authorize and check scope before reuse."""
    if not q.authorized or not q.complete or not parts:
        return "unknown", 0
    if mode not in ("ttl", "snapshot", "proof", "scan"):
        raise ValueError(mode)
    prev = {} if negative is None or q != negative[0] else negative[1]
    now = {p.name: p.version for p in parts}
    if len(now) != len(parts):
        return "unknown", 0
    # Negative control: an unexpired negative for this key and policy.
    if mode == "ttl" and prev:
        return "absent", 0
    if mode == "snapshot" and now == prev:
        return "absent", 0
    reads = 0
    for p in parts:
        if mode == "proof":
            if prev.get(p.name) == p.version:
                continue
            if q.key + q.tolerance < p.low or q.key - q.tolerance > p.high:
                continue
        reads += 1
        if any(abs(x - q.key) <= q.tolerance for x in p.rows):
            return "witness", reads
    return "absent", reads


def exercises(i):
    q = Query(i * 1000 + 31)
    base = [Part.make(str(k), [q.key + 4 * k - 1, q.key + 4 * k + 1]) for k in range(8)]
    include = Part.make("0", [q.key - 1, q.key, q.key + 1])
    # Freeze the absence for the original query and all eight original parts.
    if check(q, base, "scan")[0] != "absent":
        raise AssertionError("bad initial state")
    negative = (q, {p.name: p.version for p in base})
    variants = (
        ("same", q, base),
        ("irrelevant_change", q, [*base[:-1], Part.make("7", [q.key + 99])]),
        ("insert", q, [include, *base[1:]]),
        ("rule_widens", replace(q, tolerance=1), base),
        ("partial", replace(q, complete=False), base[1:]),
        ("revoked", replace(q, authorized=False), base),
        ("new_partition_matches", q, [*base, Part.make("8", [q.key])]),
        ("new_partition_disjoint", q, [*base, Part.make("8", [q.key + 47])]),
        (
            "possible_without_match",
            q,
            [Part.make("0", [q.key - 2, q.key + 1]), *base[1:]],
        ),
        ("grant_epoch", replace(q, epoch=2), base),
    )
    return negative, variants


def study(n=100):
    totals = {k: Counter() for k in ("scan", "ttl", "snapshot", "proof")}
    metadata_failure = 0
    for i in range(n):
        negative, variants = exercises(i)
        for _, q, parts in variants:
            truth, _ = check(q, parts, "scan")
            for mode, stats in totals.items():
                answer, opens = check(q, parts, mode, negative)
                stats.update(
                    cases=1,
                    opens=opens,
                    wrong=answer != truth,
                    unknown=answer == "unknown",
                    absent=answer == "absent",
                    witness=answer == "witness",
                )
        # Fault injection at the manifest authority. A dishonest unchanged
        # version masks a new row even with a correct new physical payload.
        _, q, parts = variants[2]
        bad = replace(parts[0], version=negative[1]["0"])
        metadata_failure += int(
            check(q, [bad, *parts[1:]], "proof", negative)[0] == "absent"
        )
    return {"modes": totals, "false_absence_if_version_lies": metadata_failure}


if __name__ == "__main__":
    print(json.dumps(study(), sort_keys=True, indent=2))
