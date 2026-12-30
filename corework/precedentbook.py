"""Replayable local cuts for the precedent reader. One separate book per plan."""

import secrets
import stat
from pathlib import Path

from . import journal
from .contract import canonical, digest, fields, fingerprint, require
from .guard import advice, tick
from .precedent import VERSION, _Evidence, _report, plan_id

_FILE = "precedent.sqlite"
_ZERO = "0" * 64
MAX_CUTS = 128


def _path(directory, create=False):
    root = Path(directory)
    if create:
        root.mkdir(mode=0o700, exist_ok=True)
    require(stat.S_ISDIR(root.lstat().st_mode), "dedicated precedent directory required")
    allowed = {_FILE + s for s in ("", "-journal", "-wal", "-shm")}
    for entry in root.iterdir():
        require(entry.name in allowed, "unexpected file in precedent directory")
        try:
            info = entry.lstat()
        except FileNotFoundError:
            continue
        require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1, "unsafe precedent file")
    return root / _FILE


def _pin(value):
    require(type(value) is str, "expected checkpoint")
    return digest(value)


def _key(command):
    require(type(command) is dict and all(type(k) is str for k in command), "invalid command")
    if command.get("op") == "open":
        fields(command, "op", "nonce", "plan")
        _pin(command["nonce"])
        return "open"
    fields(command, "op", "before", "events")
    require(command["op"] == "cut", "invalid cut")
    return f"before-{tick(command['before'])}"


class _Book:
    def __init__(self, path):
        self.head = _ZERO
        self.path = path
        self.pins = {}
        self.entries = {}
        self.cuts = []
        self.data = None
        for stored in journal.read(path):
            row = stored["event"]
            fields(row, "previous", "schema", "command")
            require(
                row["schema"] == VERSION and _key(row["command"]) == stored["key"],
                "invalid precedent record",
            )
            self.advance(row)

    def advance(self, row):
        command = row["command"]
        key = _key(command)
        require(
            row["previous"] == self.head and key not in self.entries, "broken precedent history"
        )
        if self.data is None:
            require(key == "open", "no precedent plan")
            self.data = _Evidence(command["plan"])
            summary = {"decisions": len(self.data.ids), "columns": self.data.plan["columns"]}
        else:
            require(key != "open" and len(self.cuts) < MAX_CUTS, "invalid or excess cut")
            low = self.cuts[-1]["before"] if self.cuts else 0
            high = command["before"]
            require(high > low, "cut must advance")
            self.data.add(command["events"], low, high)
            summary = {
                "before": high,
                "added": len(command["events"]),
                "received": len(self.data.events),
            }
            self.cuts.append(summary)
        n = len(self.entries) + 1
        self.head = fingerprint([VERSION, n, key, row])
        ticket = advice(
            seq=n,
            op=command["op"],
            checkpoint=self.head,
            plan_id=self.data.mark,
            summary=summary,
        )
        self.pins[self.head] = n
        self.entries[key] = (row, ticket)
        return ticket

    def append(self, previous, command):
        key = _key(command)
        row = {"previous": previous, "schema": VERSION, "command": command}
        if key in self.entries:
            old, ticket = self.entries[key]
            require(canonical(old) == canonical(row), "conflicting precedent retry")
            return {**ticket, "replayed": True}
        ticket = self.advance(row)
        seq = journal.append(self.path, ticket["seq"] - 1, key, row)
        require(seq == ticket["seq"], "invalid saved position")
        return {**ticket, "replayed": False}


def open_book(directory, plan):
    """Commit a plan. External copies of checkpoints are needed to detect rollback."""
    plan_id(plan)
    book = _Book(_path(directory, True))
    if book.entries:
        nonce = book.entries["open"][0]["command"]["nonce"]
    else:
        require(
            not book.path.exists() or book.path.stat().st_size == 0, "unknown precedent file"
        )
        nonce = secrets.token_hex(32)
    return book.append(_ZERO, {"op": "open", "nonce": nonce, "plan": plan})


def extend_book(directory, at, events, before):
    """Append one ordered block of audit receipts in [previous cut, before)."""
    book = _Book(_path(directory))
    require(book.entries, "no initialized precedent book")
    return book.append(_pin(at), {"op": "cut", "before": before, "events": events})


def inspect_book(
    directory, *, cut=None, check=None, focus=None, expect=None, local_scope=False
):
    """Replay everything, including unselected cuts. Return the requested prefix only."""
    book = _Book(_path(directory))
    require(book.entries, "no initialized precedent book")
    if expect is not None:
        require(_pin(expect) == book.data.mark, "wrong precedent plan")
    head, n = book.head, len(book.entries)
    if cut is not None:
        key = f"before-{tick(cut)}"
        require(key in book.entries, "no such recorded cut")
        ticket = book.entries[key][1]
        head, n = ticket["checkpoint"], ticket["seq"]
    if check is not None:
        require(book.pins.get(_pin(check), n + 1) <= n, "checkpoint outside selected prefix")
    cuts = book.cuts[: n - 1]
    require(
        type(local_scope) is bool and (not local_scope or focus is not None),
        "local scope requires a focused decision",
    )
    if not cuts:
        require(focus is None, "no recorded cut")
    view = _report(book.data, cuts[-1]["before"], focus, local_scope) if cuts else None
    return advice(
        schema=VERSION,
        seq=n,
        checkpoint=head,
        plan_id=book.data.mark,
        plan=book.data.plan,
        cuts=cuts,
        view=view,
    )
