"""One synthetic delivery per target. Only trusted, cooperating SQLite writers."""
from contextlib import contextmanager
from dataclasses import dataclass
import sqlite3


@dataclass(frozen=True)
class Ticket:
    target: str
    revision: int
    units: int
    generation: int


SCHEMA = """
CREATE TABLE jobs(target TEXT PRIMARY KEY, revision INTEGER NOT NULL,
                  units INTEGER NOT NULL, generation INTEGER NOT NULL,
                  granted INTEGER NOT NULL CHECK(granted IN (0,1)));
CREATE TABLE effects(seq INTEGER PRIMARY KEY, actor TEXT, target TEXT,
                     revision INTEGER, units INTEGER, generation INTEGER);
CREATE TABLE history(seq INTEGER PRIMARY KEY, action TEXT, target TEXT,
                     revision INTEGER, units INTEGER, generation INTEGER, granted INTEGER);
CREATE TRIGGER change_log AFTER UPDATE ON jobs BEGIN
    INSERT INTO history(action,target,revision,units,generation,granted)
    VALUES('update',NEW.target,NEW.revision,NEW.units,NEW.generation,NEW.granted);
END;
CREATE TRIGGER effect_log AFTER INSERT ON effects BEGIN
    INSERT INTO history(action,target,revision,units,generation,granted)
    SELECT NEW.actor,target,revision,units,generation,granted FROM jobs WHERE target=NEW.target;
END;
"""


def connect(path):
    return sqlite3.connect(path, isolation_level=None, timeout=0)


@contextmanager
def transaction(db, write=False):
    db.execute("BEGIN IMMEDIATE" if write else "BEGIN")
    try:
        yield
        db.execute("COMMIT")
    except BaseException:
        if db.in_transaction:
            db.execute("ROLLBACK")
        raise


def current(db, target):
    row, = db.execute(
        "SELECT revision,units,generation,granted,"
        "EXISTS(SELECT 1 FROM effects WHERE target=jobs.target) "
        "FROM jobs WHERE target=?", (target,))
    return row


def issue(db, target):
    with transaction(db):
        revision, units, generation, granted, done = current(db, target)
        if not granted or done:
            raise ValueError("not available")
        return Ticket(target, revision, units, generation)


def check(db, ticket):
    revision, units, generation, granted, done = current(db, ticket.target)
    if done:
        return "K"
    if not granted:
        return "D"
    if generation != ticket.generation:
        return "G"
    if (revision, units) != (ticket.revision, ticket.units):
        return "V"
    return "W"


def _append(db, ticket, actor):
    db.execute("INSERT INTO effects(actor,target,revision,units,generation) VALUES(?,?,?,?,?)",
               (actor, ticket.target, ticket.revision, ticket.units, ticket.generation))


def _locked(db, ticket, apply):
    with transaction(db, write=True):
        verdict = check(db, ticket)
        if verdict == "W":
            apply(db, ticket)
    return verdict


def submit(db, ticket):
    """The entire effect is the local row. Do not put a remote call in its place."""
    return _locked(db, ticket, lambda conn, t: _append(conn, t, "self"))
