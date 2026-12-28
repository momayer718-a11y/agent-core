"""Actual clients, persistent posts and a controlled ordering of concurrent operations."""

import sqlite3
from contextlib import closing, contextmanager
from dataclasses import dataclass
from pathlib import Path
from time import sleep

from . import board, fault

BULLETIN = board.packet("issue", 2, "Open studio · 14:30\nWorkshop 6\n")
OLD = board.packet("issue", 1, "Open studio · 13:00\nWorkshop 4\n")


@dataclass(frozen=True)
class Schedule:
    phase: str
    kill: bool
    resume_after: int = 0
    snapshot: bool = False

    def __post_init__(self):
        if self.phase not in fault.PHASES or not self.kill and self.resume_after < 1:
            raise ValueError("invalid schedule")


DROPPED = Schedule("inserted", True)
APPLIED = Schedule("committed", True)
LATE = Schedule("queued", False, 2)


def exact(row, intent):
    return isinstance(row, dict) and all(row.get(k) == v for k, v in intent.items())


def observe(action, response, intent):
    """Project what this particular client can verify onto a planning observation."""
    if action == "wait":
        return "waited"
    if "error" in response:
        return response["error"]
    if action == "retry":
        return "accepted" if exact(response.get("receipt"), intent) else "unknown"
    if response.get("busy"):
        return "open"
    if any(exact(row, intent) for row in response["rows"]):
        return "applied" if action == "audit" else "exact"
    if action == "audit":
        return "rejected"
    return "older" if response["rows"] else "empty"


class Session:
    def __init__(self, path, reader, writer, schedule, access):
        self.path = path
        self.reader = reader
        self.writer = writer
        self.schedule = schedule
        self.access = access
        self.log = []

    def release(self):
        if self.writer.poll() is None:
            fault.release(self.writer)

    def request(self, action):
        """Consume real service results. Scheduling depends only on the call number."""
        if action == "lookup":
            reply = {"rows": board.select(self.reader, BULLETIN["slot"])}
        elif action == "audit":
            reply = (
                board.inspect(self.path, BULLETIN["slot"])
                if self.access.audit
                else {"error": "unavailable"}
            )
        elif action == "wait":
            sleep(0.001)
            reply = {}
        elif action == "retry":
            try:
                reply = {"receipt": board.publish(self.path, BULLETIN)}
            except sqlite3.OperationalError as exc:
                if exc.sqlite_errorcode != sqlite3.SQLITE_BUSY:
                    raise
                reply = {"error": "busy"}
        else:
            raise ValueError("unsupported request")
        self.log.append((action, observe(action, reply, BULLETIN)))
        if len(self.log) == self.schedule.resume_after:
            self.release()
        return reply

    def finish(self):
        self.release()
        box = self.path / "edition"
        emitted = fault.print_once(self.path, BULLETIN, box)
        actual = sorted(box.glob("*.txt"))
        if sorted(emitted) != sorted(p.name for p in actual):
            raise AssertionError("print inventory")
        entries = board.read(self.path, BULLETIN["slot"])
        return {
            "copies": len(actual),
            "intact": all(
                p.read_bytes() == BULLETIN["body"].encode("utf-8") for p in actual
            ),
            "bound": sum(exact(e, BULLETIN) for e in entries),
            "old": sum(exact(e, OLD) for e in entries),
        }


@contextmanager
def open_session(folder, schedule, access, *, unique=None):
    """The host may test an advertised guarantee against a missing DB constraint."""
    path = Path(folder).resolve()
    board.create(path, unique=access.keyed if unique is None else unique)
    board.publish(path, OLD)
    with closing(board.connect(path)) as reader:
        if schedule.snapshot:
            reader.execute("BEGIN")
            board.select(reader, OLD["slot"])
        with fault.stalled(path, BULLETIN, schedule.phase) as writer:
            if schedule.kill:
                fault.crash(writer)
            yield Session(path, reader, writer, schedule, access)
