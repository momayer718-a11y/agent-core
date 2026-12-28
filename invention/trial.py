"""Host-side blind trial. Algorithms are reviewed, pure local Python functions."""

from dataclasses import asdict, dataclass
from itertools import islice
from math import prod

from .proof import FrontierLimit, check, maximal_safe


class Limit(Exception):
    pass


class Malformed(Exception):
    pass


def indices(items):
    if (
        not items
        or len(set(items)) != len(items)
        or any(type(x) is not str for x in items)
    ):
        raise ValueError("invalid inventory")
    return {x: 1 << i for i, x in enumerate(items)}


def group(row, index):
    if type(row) not in (list, tuple, set):
        raise Malformed("a group must be a collection")
    if any(type(key) is not str or key not in index for key in row) or len(
        set(row)
    ) != len(row):
        raise Malformed("unknown or repeated play")
    return sum(index[x] for x in row)


def queries(batch, index):
    rows = list(islice(batch, 33))
    if not 1 <= len(rows) <= 32:
        raise Malformed("batch size")
    return tuple(group(row, index) for row in rows)


def proposal(answer, index):
    if type(answer) is not list or any(type(row) is not tuple for row in answer):
        raise Malformed("expect a list of tuples")
    return tuple(sorted(group(row, index) for row in answer))


class Record:
    def __init__(self, items, reader, limit=8192):
        self.index = indices(items)
        self.read = reader
        self.limit = limit
        self.rows = []
        self.rounds = []
        self.fault = None

    def ask(self, batch):
        if self.fault:
            raise self.fault
        try:
            q = queries(batch, self.index)
            if self.limit is not None and len(self.rows) + len(q) > self.limit:
                raise Limit("rehearsals")
            result = tuple(self.read(q))
            if len(result) != len(q) or any(type(y) is not bool for y in result):
                raise Malformed("sensor response")
        except (Malformed, Limit) as error:
            self.fault = error
            raise
        self.rounds.append(len(q))
        self.rows.extend(zip(q, result, strict=True))
        return result


@dataclass(frozen=True)
class Result:
    case: str
    status: str
    reason: str
    exact: bool
    missing: int
    extra: int
    asked: int
    unique: int
    rounds: int
    entries: int
    minimum: int | None


def certificate_size(full, truth):
    # For disjoint groups each maximal safe set excludes exactly one member
    # per group. Otherwise count only within the separate verifier allowance.
    union = 0
    for x in truth:
        if x & union:
            try:
                return len(truth) + sum(bool(x) for x in maximal_safe(full, truth))
            except FrontierLimit:
                return None
        union |= x
    safe = prod(x.bit_count() for x in truth)
    return (
        len(truth)
        + safe
        - int(union == full and all(x.bit_count() == 1 for x in truth))
    )


def trial(w, solve, *, limit=8192, monotone=True, reader=None, keep=False):
    full = (1 << len(w.items)) - 1
    tape = Record(w.items, w.read if reader is None else reader, limit)
    reply = None
    try:
        candidate = solve(w.items, tape.ask)
        if tape.fault:
            raise tape.fault
        reply = proposal(candidate, tape.index)
        verdict = check(full, reply, tape.rows, monotone=monotone)
        status, reason = verdict.state, verdict.reason
    except Limit:
        status, reason = "unknown", "limit"
    except Malformed as e:
        status, reason = "reject", str(e)
    except (
        TypeError,
        ValueError,
        ArithmeticError,
        IndexError,
        KeyError,
        AssertionError,
        RuntimeError,
    ) as e:
        status, reason = "error", type(e).__name__
    # No reference data enters the solver or proof checker. Score afterwards.
    truth = set(w.truth)
    exact = reply == tuple(sorted(w.truth))
    if status == "verified" and not exact and reader is None:
        raise AssertionError("incorrect certificate")
    minimum = certificate_size(full, truth)
    data = Result(
        w.label,
        status,
        reason,
        exact,
        len(truth - set(reply or ())) if reply is not None else -1,
        len(set(reply or ()) - truth) if reply is not None else -1,
        len(tape.rows),
        len({q for q, _ in tape.rows}),
        len(tape.rounds),
        sum(x.bit_count() for x, _ in tape.rows),
        minimum,
    )
    return (data, tape, reply) if keep else asdict(data)
