"""An append-only local recording of as-of attribution views, independent of work ledgers."""

import secrets
import stat
from pathlib import Path

from . import journal
from .contract import canonical, digest, fields, fingerprint, require
from .guard import advice, tick
from .narrowing import history
from .trace import VERSION, trace, validate

_FILE = "trace.sqlite"
_ZERO = "0" * 64
MAX_CUTS = 128


def _path(directory, create=False):
    root = Path(directory)
    if create:
        root.mkdir(mode=0o700, exist_ok=True)
    require(stat.S_ISDIR(root.lstat().st_mode), "expected a dedicated trace directory")
    allowed = {_FILE + suffix for suffix in ("", "-wal", "-journal", "-shm")}
    for file in root.iterdir():
        require(file.name in allowed, "unexpected file in trace directory")
        try:
            info = file.lstat()
        except FileNotFoundError:
            continue
        require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1, "unsafe trace file")
    return root / _FILE


def _key(command):
    require(type(command) is dict, "expected a trace command")
    if command.get("op") == "open":
        fields(command, "op", "windows", "nonce")
        digest(command["nonce"])
        return "open"
    fields(command, "op", "before", "events")
    require(command["op"] == "cut" and type(command["events"]) is list, "invalid cut")
    return f"cut-{tick(command['before'])}"


class _Series:
    def __init__(self):
        self.head = _ZERO
        self.seq = 0
        self.last = -1
        self.entries = {}
        self.events = []
        self.pins = {}
        self.cuts = []

    def _cut(self, command):
        before = command["before"]
        chunk = command["events"]
        require(
            self.seq and self.last < before, "advance from an initialized book to a later cut"
        )
        require(len(self.cuts) < MAX_CUTS, "at most 128 cuts per book")
        for r in chunk:
            require(
                type(r) is dict and self.last <= tick(r.get("seen")) < before,
                "arrival outside the new interval",
            )
        self.events.extend(chunk)
        result = trace({"events": self.events, "windows": self.windows}, before)
        fixed = result["fixed"]
        row = {
            "before": before,
            "count": len(self.events),
            "sources": fixed["sources"],
            "complete": result["complete"],
            "state": fixed["state"],
            "mixed_feasible": result["mixed"]["feasible"],
            "evidence": result["evidence"],
            "view": fingerprint(result),
        }
        self.cuts.append(row)
        self.last = before
        self.timeline()
        return row

    def timeline(self):
        active = [r for r in self.cuts if r["state"] != "empty"]
        if not active:
            return None
        raw = history([{"before": r["before"], "sources": r["sources"]} for r in active])
        full = next((r for r in active if r["state"] == "unique"), None)
        return {
            "candidate_history": raw,
            "first_complete_singleton": None if full is None else full["before"],
        }

    def advance(self, previous, command):
        key = _key(command)
        require(
            key not in self.entries and digest(previous) == self.head, "stale or repeated cut"
        )
        if key == "open":
            require(self.seq == 0, "already initialized")
            self.windows = command["windows"]
            self.version = validate(self.windows)
            result = {"sources": sorted(self.windows)}
        else:
            result = self._cut(command)
        event = {
            "previous": previous,
            "command": command,
            "result": result,
            "version": self.version,
        }
        self.seq += 1
        self.head = fingerprint([VERSION, self.seq, key, event])
        receipt = advice(
            seq=self.seq,
            op=command["op"],
            checkpoint=self.head,
            version=self.version,
            summary=result,
        )
        self.entries[key] = (event, receipt)
        self.pins[self.head] = self.seq
        return event, receipt


def _load(path):
    state = _Series()
    for row in journal.read(path):
        saved = row["event"]
        fields(saved, "previous", "command", "result", "version")
        require(_key(saved["command"]) == row["key"], "trace key mismatch")
        actual, _ = state.advance(saved["previous"], saved["command"])
        require(
            canonical(actual) == canonical(saved), "stored trace differs from reconstruction"
        )
    return state


def _append(path, state, previous, command):
    key = _key(command)
    if key in state.entries:
        event, receipt = state.entries[key]
        require(
            event["previous"] == previous and canonical(event["command"]) == canonical(command),
            "conflicting retry",
        )
        return {**receipt, "replayed": True}
    event, receipt = state.advance(previous, command)
    seq = journal.append(path, state.seq - 1, key, event)
    require(seq == state.seq, "trace append mismatch")
    return {**receipt, "replayed": False}


def open_trace(directory, windows):
    validate(windows)
    path = _path(directory, create=True)
    state = _load(path)
    if state.seq:
        nonce = state.entries["open"][0]["command"]["nonce"]
    else:
        require(not path.exists() or path.stat().st_size == 0, "unrecognized trace file")
        nonce = secrets.token_hex(32)
    return _append(path, state, _ZERO, {"op": "open", "nonce": nonce, "windows": windows})


def extend_trace(directory, at, events, before):
    """Freeze only new arrivals in [previous cut, before). Same arguments replay one receipt."""
    path = _path(directory)
    state = _load(path)
    require(state.seq, "no initialized trace")
    return _append(path, state, digest(at), {"op": "cut", "before": before, "events": events})


def inspect_trace(directory, *, check=None, cut=None, focus=None, max_lag=None, exit_lag=None):
    """Verify the whole book, then expose only a chosen recorded prefix."""
    state = _load(_path(directory))
    require(state.seq, "no initialized trace")
    if cut is not None:
        key = f"cut-{tick(cut)}"
        require(key in state.entries, "cut not recorded")
        receipt = state.entries[key][1]
        seq, head = receipt["seq"], receipt["checkpoint"]
        state.cuts = state.cuts[: seq - 1]
        state.events = state.events[: receipt["summary"]["count"]]
    else:
        seq, head = state.seq, state.head
    if check is not None:
        require(
            state.pins.get(digest(check), seq + 1) <= seq, "checkpoint not in selected prefix"
        )
    info = None
    if state.cuts:
        case = {"windows": state.windows, "events": state.events}
        info = trace(
            case, state.cuts[-1]["before"], focus=focus, max_lag=max_lag, exit_lag=exit_lag
        )
    else:
        require(
            focus is None and max_lag is None and exit_lag is None,
            "no recorded cut in this trace",
        )
    return advice(
        seq=seq,
        checkpoint=head,
        version=state.version,
        windows=state.windows,
        cuts=state.cuts,
        timeline=state.timeline(),
        view=info,
    )
