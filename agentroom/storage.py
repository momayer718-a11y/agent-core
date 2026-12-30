"""One local file per room. No network drive, implicit file discovery or merge."""

import fcntl
import os
import secrets
import shutil
import stat
import tempfile
from contextlib import contextmanager
from copy import deepcopy
from pathlib import Path

from corework.contract import canonical, digest, require
from corework.files import MAX_JSON, decode

from .engine import WRITES, Room, allowed, initial


def load(path):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as stream:
        s = os.fstat(fd)
        require(
            stat.S_ISREG(s.st_mode) and s.st_nlink == 1,
            "need a local regular file without links",
        )
        return decode(stream.read(MAX_JSON + 1))


def _store(path, doc, *, create):
    path = Path(path)
    payload = canonical(doc) + b"\n"
    require(len(payload) <= MAX_JSON, "room size limit reached")
    fd, out = tempfile.mkstemp(prefix=".agentroom-", dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(payload)
            stream.flush()
            os.fsync(stream.fileno())
        if create:
            os.link(out, path)
        else:
            os.replace(out, path)
    finally:
        Path(out).unlink(missing_ok=True)


@contextmanager
def _guard(path):
    # The lock is on a stable sibling. The data file is atomically replaced.
    path = Path(path)
    flags = os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW | os.O_NONBLOCK
    fd = os.open(path.with_name("." + path.name + ".lock"), flags, 0o600)
    try:
        s = os.fstat(fd)
        require(stat.S_ISREG(s.st_mode) and s.st_nlink == 1, "unusable lock file")
        fcntl.flock(fd, fcntl.LOCK_EX)
        yield
    finally:
        os.close(fd)


def create(path, plan):
    doc = initial(plan, secrets.token_hex(32))
    with tempfile.TemporaryDirectory() as tmp:
        room = Room(doc, tmp)
        snapshot = room.call("observer", "status", {})
    _store(path, doc, create=True)
    return snapshot


@contextmanager
def loaded(path, since=None, *, full=False):
    with tempfile.TemporaryDirectory() as tmp:
        room = Room(load(path), tmp, native=full)
        if since is not None:
            require(digest(since) in room.pins, "known checkpoint missing or different history")
        yield room


class Session:
    """Tools cannot alter the room path or the host-supplied participant."""

    def __init__(self, path, actor, since=None):
        self.path = Path(path).absolute()
        self.actor = actor
        with loaded(self.path, since) as room:
            self.tools = allowed(room.plan, actor)
            self._remember(room)

    def _remember(self, room):
        # Reads use only the checked view, not temporary files. Reuse it only if
        # the entire document is identical. Never trust a claimed pin alone.
        self.since = room.pins[-1]
        self._projected = room
        self._checked = canonical(room.doc)

    def call(self, op, args):
        require(op in self.tools, "tool not available to this participant")
        if op not in WRITES:
            if canonical(load(self.path)) == self._checked:
                return deepcopy(self._projected.call(self.actor, op, args))
            return self._call(op, args)
        with _guard(self.path):
            return self._call(op, args)

    def _call(self, op, args):
        with loaded(self.path, self.since) as room:
            result = room.call(self.actor, op, deepcopy(args))
            if op in WRITES and not result["replayed"]:
                _store(self.path, room.doc, create=False)
            self._remember(room)
            return deepcopy(result)


def checkout(source, dest, since=None):
    """Create a portable copy, never replace another room."""
    with loaded(source, since) as room:
        _store(dest, room.doc, create=True)
        return room.call("observer", "status", {})


def advance(path, incoming, expected, *, sender=None):
    """A deliberate handback to a trusted host. No automatic conflict resolution."""
    with loaded(incoming) as other:
        require(digest(expected) == other.pins[-1], "wrong incoming checkpoint")
        with _guard(path), loaded(path) as local:
            require(
                local.pins == other.pins[: len(local.pins)],
                "older or divergent copy, keep both",
            )
            if sender is not None:
                allowed(local.plan, sender)
                suffix = other.doc["events"][len(local.doc["events"]) :]
                require(
                    all(e["actor"] == sender for e in suffix),
                    "unexpected participant in new events",
                )
            if len(local.pins) < len(other.pins):
                _store(path, other.doc, create=False)
        return other.call("observer", "status", {})


def native(path, dest, since=None):
    """Create a separate readback copy for standard Core inspection."""
    with loaded(path, since, full=True) as room:
        shutil.copytree(room.root, dest)
        return {
            "room_checkpoint": room.pins[-1],
            "core_checkpoint": room.view["checkpoint"],
            "summary": room.view["summary"],
        }
