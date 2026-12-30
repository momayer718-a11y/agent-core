"""Fixed workload and append-only paired completion receipts in a dedicated directory."""

import secrets
import stat
from pathlib import Path

from . import journal
from .balance import MAX_JOBS, VERSION, balance, validate
from .contract import canonical, digest, fields, fingerprint, require
from .guard import advice, tick
from .twostream import as_seen

_FILE = "balance.sqlite"
_ZERO = "0" * 64
MAX_CUTS = 128


def _path(directory, create=False):
    root = Path(directory)
    if create:
        root.mkdir(mode=0o700, exist_ok=True)
    require(stat.S_ISDIR(root.lstat().st_mode), "dedicated balance directory required")
    allowed = {_FILE + s for s in ("", "-journal", "-wal", "-shm")}
    for entry in root.iterdir():
        require(entry.name in allowed, "unexpected file in balance directory")
        try:
            info = entry.lstat()
        except FileNotFoundError:
            continue
        require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1, "unsafe balance file")
    return root / _FILE


def _pin(value):
    require(type(value) is str, "expected checkpoint text")
    return digest(value)


def _key(command):
    require(type(command) is dict, "invalid balance command")
    if command.get("op") == "open":
        fields(command, "op", "nonce", "manifest")
        _pin(command["nonce"])
        validate(command["manifest"])
        return "open"
    fields(command, "op", "before", "events")
    require(
        command["op"] == "cut"
        and type(command["events"]) is list
        and len(command["events"]) <= 2 * MAX_JOBS,
        "invalid balance cut",
    )
    # Validate nested types on retries too. Canonical JSON alone equates arrays and tuples.
    as_seen(command["events"], command["before"])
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
        view = balance({**self.manifest, "events": self.events}, before)
        result = {
            "before": before,
            "received": len(self.events),
            "evidence": view["evidence"],
            "view": fingerprint(view),
            "state": view["state"],
            "complete": view["complete"],
            "joint": None if view["verdict"] is None else view["verdict"]["joint"],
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
            self.version = validate(self.manifest)
            result = {"jobs": len(self.manifest["jobs"]), "capacity": self.manifest["capacity"]}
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
        require(_key(row["command"]) == record["key"], "stored balance key mismatch")
        copy, _ = book.advance(row["previous"], row["command"])
        require(canonical(copy) == canonical(row), "stored comparison differs from replay")
    return book


def _append(path, book, previous, command):
    k = _key(command)
    if k in book.entries:
        event, ticket = book.entries[k]
        require(
            event["previous"] == previous and canonical(command) == canonical(event["command"]),
            "conflicting balance retry",
        )
        return {**ticket, "replayed": True}
    row, ticket = book.advance(previous, command)
    n = journal.append(path, ticket["seq"] - 1, k, row)
    require(n == ticket["seq"], "unexpected journal position")
    return {**ticket, "replayed": False}


def open_balance(directory, manifest):
    """Commit the workload before the comparison. Retrying the same open gives its original pin."""
    validate(manifest)
    path = _path(directory, True)
    book = _load(path)
    if book.entries:
        nonce = book.entries["open"][0]["command"]["nonce"]
    else:
        require(not path.exists() or path.stat().st_size == 0, "unrecognized balance file")
        nonce = secrets.token_hex(32)
    return _append(path, book, _ZERO, {"op": "open", "nonce": nonce, "manifest": manifest})


def extend_balance(directory, at, events, before):
    """Append only receipts arriving in [the last cut, before)."""
    path = _path(directory)
    book = _load(path)
    require(book.entries, "no initialized balance book")
    return _append(path, book, _pin(at), {"op": "cut", "before": before, "events": events})


def inspect_balance(directory, *, check=None, cut=None, focus=None):
    """Check the full book before showing an earlier view. A pin must belong to that prefix."""
    book = _load(_path(directory))
    require(book.entries, "no initialized balance book")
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
        view = balance({**book.manifest, "events": visible}, last["before"], focus=focus)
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
