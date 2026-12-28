"""Compile trusted, finite equality predicates to a shared, vectorized scan.

Rows are (object, action) pairs. The task is existential, not top-k retrieval.
Work units are logical pages and dense 64-lane row blocks, not elapsed time.
"""

from collections import defaultdict
from dataclasses import dataclass
from math import ceil
from random import Random
from statistics import median

from agent_core import sha


@dataclass(frozen=True)
class Source:
    tenant: str
    snapshot: str
    pages: tuple

    @classmethod
    def make(cls, tenant, pages):
        pages = tuple(tuple(tuple(row) for row in page) for page in pages)
        return cls(tenant, sha(pages), pages)


@dataclass(frozen=True)
class Request:
    key: str
    pair: tuple[int, int]
    tenant: str
    snapshot: str
    scope: str
    allowed: bool = True

    def __post_init__(self):
        if (
            not all(
                type(v) is str and v
                for v in (self.tenant, self.scope, self.snapshot, self.key)
            )
            or type(self.allowed) is not bool
            or not valid(self.pair)
        ):
            raise ValueError("malformed request")


@dataclass(frozen=True)
class Answer:
    subject: str
    state: str
    witness: tuple[int, int] | None


def valid(pair):
    return (
        isinstance(pair, tuple) and len(pair) == 2 and all(type(x) is int for x in pair)
    )


def answer(q, position=None, *, complete=False):
    state = "found" if position is not None else "absent" if complete else "unknown"
    return Answer(
        sha((q.key, q.pair, q.tenant, q.snapshot, q.scope, q.allowed)), state, position
    )


def oracle(src, q):
    if not q.allowed or (q.tenant, q.snapshot) != (src.tenant, src.snapshot):
        return answer(q)
    for p, page in enumerate(src.pages):
        for r, row in enumerate(page):
            if row == q.pair:
                return answer(q, (p, r))
    return answer(q, complete=True)


def compile_masks(group):
    obj, action = defaultdict(int), defaultdict(int)
    for i, q in enumerate(group):
        obj[q.pair[0]] |= 1 << i
        action[q.pair[1]] |= 1 << i
    return obj, action


def scan(src, queries, width, *, stream=True, compact=False, limit=None, on_reply=None):
    """Scope includes policy, purpose and permission epoch, pinned by the host."""
    if width < 1 or (limit is not None and limit < 0):
        raise ValueError("invalid capacity")
    if (
        not all(valid(row) for page in src.pages for row in page)
        or sha(src.pages) != src.snapshot
    ):
        raise ValueError("source changed")
    out, at, groups = {}, {}, defaultdict(list)
    seen = set()
    for q in queries:
        if q.key in seen:
            raise ValueError("non-unique request")
        seen.add(q.key)
        if not q.allowed or (q.tenant, q.snapshot) != (src.tenant, src.snapshot):
            out[q.key] = answer(q)
            at[q.key] = 0
        else:
            groups[q.scope].append(q)

    def emit(key, page):
        if key not in at:
            at[key] = page
        if on_reply is not None:
            on_reply(key, out[key], page)

    for key in list(at):
        emit(key, 0)
    reads = blocks = compile_rows = 0
    for batch in groups.values():
        for start in range(0, len(batch), width):
            group = batch[start : start + width]
            remaining = group
            live = (1 << len(remaining)) - 1
            obj, action = compile_masks(remaining)
            compile_rows += len(remaining)
            covered = 0
            for p, page in enumerate(src.pages):
                if not live or (limit is not None and reads >= limit):
                    break
                reads += 1
                covered += 1
                blocks += len(page) * ceil(len(remaining) / 64)
                for r, (x, y) in enumerate(page):
                    # Intersect per row before accumulating: never splice witnesses.
                    hit = obj.get(x, 0) & action.get(y, 0) & live
                    live ^= hit
                    while hit:
                        low = hit & -hit
                        q = remaining[low.bit_length() - 1]
                        out[q.key] = answer(q, (p, r))
                        if stream:
                            emit(q.key, reads)
                        hit ^= low
                if (
                    compact
                    and 0 < live.bit_count() <= len(remaining) // 2
                    and len(remaining) > 64
                ):
                    remaining = [q for i, q in enumerate(remaining) if live & (1 << i)]
                    compile_rows += len(remaining)
                    live = (1 << len(remaining)) - 1
                    obj, action = compile_masks(remaining)
            for q in group:
                if q.key not in out:
                    out[q.key] = answer(q, complete=covered == len(src.pages))
                if q.key not in at:
                    emit(q.key, reads)
    return out, at, {"pages": reads, "blocks": blocks, "compiled_lanes": compile_rows}


def fixture(n=1024, tail=16, seed=718):
    src = Source.make(
        "lab", [[(i, i + 10000) for i in range(p * 8, p * 8 + 8)] for p in range(128)]
    )
    rng = Random(seed)
    queries = []
    for j in range(n):
        a = rng.randrange(32)
        b = a if j >= tail else (a + 1) % 32
        queries.append(
            Request(str(j), (a, b + 10000), src.tenant, src.snapshot, "shared")
        )
    rng.shuffle(queries)
    return src, queries


def study():
    metrics = {}
    for tail in (0, 16, 1024):
        src, qs = fixture(tail=tail)
        expected = {q.key: oracle(src, q) for q in qs}
        values = {x for page in src.pages for x, _ in page}
        actions = {y for page in src.pages for _, y in page}
        metrics[str(tail)] = {
            "spliced_false": sum(
                q.pair[0] in values
                and q.pair[1] in actions
                and expected[q.key].state == "absent"
                for q in qs
            )
        }
        for name, w, stream, compact in (
            ("serial", 1, True, False),
            ("wave64", 64, True, False),
            ("barrier", 1024, False, False),
            ("stream", 1024, True, False),
            ("compact", 1024, True, True),
        ):
            out, t, counts = scan(src, qs, w, stream=stream, compact=compact)
            if out != expected:
                raise AssertionError("different judgments or provenance")
            metrics[str(tail)][name] = {
                **counts,
                "median_page": median(t.values()),
                "by_four": sum(v <= 4 for v in t.values()),
            }
    return metrics


if __name__ == "__main__":
    import json

    print(json.dumps(study(), indent=2))
