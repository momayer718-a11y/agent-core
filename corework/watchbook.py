"""A small, separate, single-episode journal for replaying advance advice.

The host supplies times, never from the future, and reveals the next request
only after preparation. We enforce record order, not honesty of that host.
"""

import secrets
import stat
from pathlib import Path

from . import journal
from .contract import canonical, digest, fields, fingerprint, identifier, require
from .decisionlog import replay
from .firstloss import score
from .forecast import compile_table, forecast
from .guard import Guard, advice, tick
from .returning import ReturnGuard

_DB = "advice.sqlite"
_EMPTY = "0" * 64


def _file(directory, create=False):
    root = Path(directory)
    if create:
        root.mkdir(mode=0o700, exist_ok=True)
    require(stat.S_ISDIR(root.lstat().st_mode), "book must be a separate directory")
    allowed = {_DB + s for s in ("", "-journal", "-wal", "-shm")}
    for f in root.iterdir():
        require(f.name in allowed, "use a directory dedicated to this book")
        try:
            st = f.lstat()
        except FileNotFoundError:
            # A concurrent transaction may have removed its temporary journal.
            continue
        require(stat.S_ISREG(st.st_mode) and st.st_nlink == 1, "unsafe book file")
    return root / _DB


def _key(command):
    require(type(command) is dict and type(command.get("op")) is str, "expected book command")
    op = command["op"]
    if op == "open":
        fields(command, "op", "reference", "table", "start", "confirm_return", "nonce")
        digest(command["nonce"])
        return "open"
    if op == "prepare":
        fields(command, "op", "tick", "records")
        return fingerprint([op, tick(command["tick"])])
    if op == "advise":
        fields(command, "op", "id", "query")
        identifier(command["query"])
    else:
        require(op == "feedback", "unknown book command")
        fields(command, "op", "id", "tick", "outcome")
        identifier(command["outcome"])
        tick(command["tick"])
    return fingerprint([op, identifier(command["id"])])


class _Episode:
    def __init__(self):
        self.seq = 0
        self.head = _EMPTY
        self.receipts = {}
        self.keys = {}
        self.clock = self.cut = -1
        self.records, self.events = [], []
        self.pending = None
        self.rows = {}
        self.stopped = {}

    def _start(self, c):
        require(not self.seq and type(c["start"]) is bool, "invalid initial command")
        self.reader = compile_table(c["table"])
        require(type(c["confirm_return"]) is bool, "invalid return option")
        self.guard = (ReturnGuard if c["confirm_return"] else Guard)(c["reference"])
        self.reference = fingerprint(c["reference"])
        self.version = fingerprint(c["table"])
        self.start = c["start"]
        self.queries = sorted(
            {r["key"][0] if "key" in r else r["query"] for r in c["table"]["rules"]}
        )
        return {
            "schema": "advice-book-1",
            "queries": self.queries,
            "start": self.start,
            "confirm_return": c["confirm_return"],
        }

    def _prepare(self, c):
        now, rows = c["tick"], c["records"]
        require(self.pending is None, "pending frame already prepared")
        require(now > self.clock, "next frame must be later than all recorded events")
        require(type(rows) is list, "expected newly arrived records")
        for row in rows:
            fields(row, "source", "tick", "seen", "value")
            require(self.cut <= tick(row["seen"]) < now, "outside this arrival interval")
        self.records.extend(rows)
        frame = self.guard.scan(self.records, now, extra=self.queries, stopped=self.stopped)
        # The arrival interval is closed. A superseded tick can never become
        # the latest again. Keep one event per channel here, while the journal
        # retains every original command and late arrival for exact replay.
        self.records = list(frame["latest"].values())
        self.pending = frame
        self.clock = self.cut = now
        return {"frame": frame}

    def _advise(self, c):
        require(self.pending is not None, "prepare a frame before revealing the query")
        q, name = c["query"], c["id"]
        require(name not in self.rows, "duplicate prediction")
        row = next((r for r in self.pending["rows"] if r["query"] == q), None)
        require(row is not None, "query outside the prepared set")
        case = {
            "query": q,
            "history": [[r["query"], r["outcome"]] for r in self.rows.values()],
            "start": self.start,
        }
        raw = forecast(self.reader, case)
        proposal = raw["output"]
        blocked = row["state"] != "pass"
        event = {
            "op": "predict",
            "id": name,
            "tick": self.clock,
            "query": q,
            "version": self.version,
            "input": fingerprint([self.head, case]),
            "proposal": proposal,
            "hold": blocked,
        }
        self.events.append(event)
        self.rows[name] = {**event, "outcome": None, "observed": None}
        self.pending = None
        return {
            "event": event,
            "prepared_at": self.head,
            "status": row,
            "basis": raw["observed"],
            "output": None if blocked else proposal,
            "reason": row["state"] if blocked else raw["reason"],
        }

    def _feedback(self, c):
        require(self.pending is None, "complete the prepared request before adding feedback")
        require(c["tick"] >= self.clock, "cannot backdate feedback")
        row = self.rows.get(c["id"])
        require(
            row is not None and row["outcome"] is None, "missing or already observed request"
        )
        self.clock = c["tick"]
        row.update(outcome=c["outcome"], observed=self.clock)
        self.events.append({**c, "op": "observe"})
        conflict = row["proposal"] is not None and row["proposal"] != c["outcome"]
        if conflict:
            self.stopped.setdefault(row["query"], c["id"])
        return {"id": c["id"], "contradiction": conflict, "stopped": dict(self.stopped)}

    def advance(self, command, previous):
        key = _key(command)
        require(key not in self.receipts, "duplicate record")
        require(digest(previous) == self.head, "stale or mismatched book checkpoint")
        op = command["op"]
        require(self.seq or op == "open", "book must start with a header")
        handlers = {
            "open": self._start,
            "prepare": self._prepare,
            "advise": self._advise,
            "feedback": self._feedback,
        }
        result = handlers[op](command)
        event = {"previous": previous, "command": command, "result": result}
        self.seq += 1
        self.head = fingerprint(["advice-book-1", self.seq, key, event])
        self.receipts[key] = advice(
            op=op,
            seq=self.seq,
            version=self.version,
            reference=self.reference,
            checkpoint=self.head,
            **result,
        )
        self.keys[key] = event
        return event

    def summary(self):
        logged = replay(self.events)
        require(
            canonical(logged) == canonical(list(self.rows.values())),
            "prediction replay disagrees",
        )
        scored = score([{k: v[k] for k in ("proposal", "outcome", "hold")} for v in logged])
        receipts = list(self.receipts.values())
        by_id = {r["event"]["id"]: r for r in receipts if r["op"] == "advise"}
        # Count only a definite first mismatch and an explicit earlier warning.
        # Unavailable data can withhold a proposal but cannot earn warning credit.
        exact = len(scored["first"]) == 1 and not scored["may_be_clean"]
        first = scored["first"][0] if exact else None
        if exact:
            item = logged[first - 1]
            issue = by_id[item["id"]]
            verdict = {"hold": "flagged", "unknown": "unavailable", "pass": "missed"}[
                issue["status"]["state"]
            ]
            before = {
                "verdict": verdict,
                "position": first,
                "query": item["query"],
                "tick": item["tick"],
                "prepared_at": issue["prepared_at"],
            }
        else:
            before = {
                "verdict": "unresolved" if scored["first"] else "no_observed_error",
                "position": None,
            }
        return advice(
            seq=self.seq,
            checkpoint=self.head,
            version=self.version,
            reference=self.reference,
            through_tick=None if self.clock < 0 else self.clock,
            pending=self.pending,
            decisions=logged,
            first_error=before,
            score=scored,
            stopped=self.stopped,
            receipts=receipts,
        )


def _load(path):
    state = _Episode()
    for row in journal.read(path):
        event = row["event"]
        fields(event, "previous", "command", "result")
        require(_key(event["command"]) == row["key"], "incorrect journal key")
        actual = state.advance(event["command"], event["previous"])
        require(canonical(actual) == canonical(event), "record differs from recomputed advice")
    return state


def _write(path, state, command, previous):
    key = _key(command)
    if key in state.receipts:
        old = state.keys[key]
        require(
            previous == old["previous"] and canonical(old["command"]) == canonical(command),
            "conflicting retry, use the original request and checkpoint",
        )
        return {**state.receipts[key], "replayed": True}
    event = state.advance(command, previous)
    require(
        journal.append(path, state.seq - 1, key, event) == state.seq,
        "unexpected journal sequence",
    )
    return {**state.receipts[key], "replayed": False}


def open_book(directory, table, reference, *, start=False, confirm_return=False):
    """Commit the frozen table and reference in their own directory."""
    path = _file(directory, create=True)
    state = _load(path)
    if state.seq:
        nonce = state.keys["open"]["command"]["nonce"]
    else:
        require(not path.exists() or path.stat().st_size == 0, "unrecognized book file")
        nonce = secrets.token_hex(32)
    return _write(
        path,
        state,
        {
            "op": "open",
            "table": table,
            "reference": reference,
            "start": start,
            "confirm_return": confirm_return,
            "nonce": nonce,
        },
        _EMPTY,
    )


def record(directory, at, command):
    """Use the preceding receipt's checkpoint. Identical retries return that old receipt."""
    path = _file(directory)
    state = _load(path)
    require(state.seq, "no initialized book")
    require(_key(command) != "open", "cannot replace an open book")
    return _write(path, state, command, digest(at))


def inspect_book(directory, *, check=None):
    """Verify the whole book, optionally checking that an earlier head still exists."""
    state = _load(_file(directory))
    require(state.seq, "no initialized book")
    if check is not None:
        require(
            digest(check) in {r["checkpoint"] for r in state.receipts.values()},
            "book is missing the supplied checkpoint",
        )
    return state.summary()
