"""Append-only evidence comparisons in a separate, trusted local directory."""

import secrets
import stat
from pathlib import Path

from . import journal
from .contract import canonical, digest, fields, fingerprint, require
from .contrast import MAX_JOBS, VERSION, contrast, validate
from .guard import advice, tick
from .splitlog import asof

_FILE = "contrast.sqlite"
_ZERO = "0" * 64
MAX_CUTS = 128


def _path(directory, create=False):
    root = Path(directory)
    if create:
        root.mkdir(mode=0o700, exist_ok=True)
    require(stat.S_ISDIR(root.lstat().st_mode), "dedicated contrast directory required")
    allowed = {_FILE + s for s in ("", "-journal", "-wal", "-shm")}
    for entry in root.iterdir():
        require(entry.name in allowed, "unexpected file in contrast directory")
        try:
            info = entry.lstat()
        except FileNotFoundError:
            continue
        require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1, "unsafe contrast file")
    return root / _FILE


def _pin(value):
    require(type(value) is str, "expected checkpoint text")
    return digest(value)


def _key(command):
    require(
        type(command) is dict
        and all(type(k) is str for k in command)
        and type(command.get("op")) is str,
        "invalid contrast command",
    )
    if command.get("op") == "open":
        fields(command, "op", "nonce", "manifest")
        _pin(command["nonce"])
        validate(command["manifest"])
        return "open"
    fields(command, "op", "before", "events")
    require(
        command["op"] == "cut"
        and type(command["events"]) is list
        and len(command["events"]) <= 10 * MAX_JOBS,
        "invalid contrast cut",
    )
    # Validate nested types on retries too. Canonical JSON alone equates arrays and tuples.
    asof(command["events"], command["before"])
    return f"before-{command['before']}"


class _Record:
    def __init__(self):
        self.head = _ZERO
        self.last = -1
        self.entries = {}
        self.events = []
        self.cuts = []
        self.pins = {}
        self.manifest = None

    def _step(self, c):
        before = c["before"]
        require(self.manifest is not None and before > self.last, "need a strictly later cut")
        require(len(self.cuts) < MAX_CUTS, "at most 128 cuts")
        for event in c["events"]:
            require(self.last <= event["seen"] < before, "receipt outside new interval")
        self.events.extend(c["events"])
        view = contrast({**self.manifest, "events": self.events}, before)
        result = {
            "before": before,
            "received": len(self.events),
            "evidence": view["evidence"],
            "view": fingerprint(view),
            "complete": view["complete"],
            "relations": {k: v["relation"] for k, v in view["sides"].items()},
        }
        self.cuts.append(result)
        self.last = before
        return result

    def advance(self, previous, command):
        k = _key(command)
        require(
            k not in self.entries and _pin(previous) == self.head, "stale or duplicate command"
        )
        if k == "open":
            require(not self.entries, "book already initialized")
            self.manifest = command["manifest"]
            self.version = VERSION
            result = {
                "jobs": len(validate(self.manifest)),
                "sides": len(self.manifest["order"]),
            }
        else:
            result = self._step(command)
        row = {
            "previous": previous,
            "version": self.version,
            "command": command,
            "summary": result,
        }
        n = len(self.entries) + 1
        self.head = fingerprint([VERSION, n, k, row])
        ticket = advice(
            seq=n, op=command["op"], checkpoint=self.head, version=self.version, summary=result
        )
        self.entries[k] = (row, ticket)
        self.pins[self.head] = n
        return row, ticket


def _load(path):
    book = _Record()
    for record in journal.read(path):
        row = record["event"]
        fields(row, "previous", "version", "command", "summary")
        require(_key(row["command"]) == record["key"], "stored contrast key mismatch")
        copy, _ = book.advance(row["previous"], row["command"])
        require(canonical(copy) == canonical(row), "stored comparison differs from replay")
    return book


def _append(path, book, previous, command):
    k = _key(command)
    if k in book.entries:
        event, ticket = book.entries[k]
        require(
            event["previous"] == previous and canonical(command) == canonical(event["command"]),
            "conflicting contrast retry",
        )
        return {**ticket, "replayed": True}
    row, ticket = book.advance(previous, command)
    n = journal.append(path, ticket["seq"] - 1, k, row)
    require(n == ticket["seq"], "unexpected journal position")
    return {**ticket, "replayed": False}


def open_contrast(directory, manifest):
    """Commit the workload before the comparison. Retrying the same open gives its original pin."""
    validate(manifest)
    path = _path(directory, True)
    book = _load(path)
    if book.entries:
        nonce = book.entries["open"][0]["command"]["nonce"]
    else:
        require(not path.exists() or path.stat().st_size == 0, "unrecognized contrast file")
        nonce = secrets.token_hex(32)
    return _append(path, book, _ZERO, {"op": "open", "nonce": nonce, "manifest": manifest})


def extend_contrast(directory, at, events, before):
    """Append only receipts arriving in [the last cut, before)."""
    path = _path(directory)
    book = _load(path)
    require(book.entries, "no initialized contrast book")
    return _append(path, book, _pin(at), {"op": "cut", "before": before, "events": events})


def inspect_contrast(directory, *, check=None, cut=None, focus=None):
    """Check the full book before showing an earlier view. A pin must belong to that prefix."""
    book = _load(_path(directory))
    require(book.entries, "no initialized contrast book")
    n, head = len(book.entries), book.head
    if cut is not None:
        k = f"before-{tick(cut)}"
        require(k in book.entries, "cut not recorded")
        ticket = book.entries[k][1]
        n, head = ticket["seq"], ticket["checkpoint"]
    if check is not None:
        require(book.pins.get(_pin(check), n + 1) <= n, "checkpoint outside selected prefix")
    cuts = book.cuts[: n - 1]
    view = None
    if cuts:
        last = cuts[-1]
        visible = book.events[: last["received"]]
        view = contrast({**book.manifest, "events": visible}, last["before"], focus=focus)
    else:
        require(focus is None, "no receipts recorded")
    return advice(
        seq=n,
        checkpoint=head,
        version=book.version,
        manifest=book.manifest,
        cuts=cuts,
        view=view,
    )
