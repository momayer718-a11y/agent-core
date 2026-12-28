"""A persistent synthetic write target with delayed commits and visibility."""

import json
import os
import sqlite3
from contextlib import closing, contextmanager
from dataclasses import dataclass


def _validate(config):
    strings = ("slot", "digest", "key")
    integers = ("revision", "delay", "lag")
    flags = ("audit", "keyed", "lose_retry", "stale")
    if not isinstance(config, dict) or set(config) != {
        *strings,
        *integers,
        *flags,
        "initial",
    }:
        raise ValueError("Expected the complete target configuration")
    if any(not isinstance(config[k], str) or not config[k] for k in strings):
        raise ValueError("Slot, digest and key must be nonempty strings")
    if any(type(config[k]) is not int or config[k] < 0 for k in integers):
        raise ValueError("Revision, delay and lag must be nonnegative integers")
    if config["revision"] < 1:
        raise ValueError("Revision must be positive")
    if any(type(config[k]) is not bool for k in flags):
        raise ValueError("Expected boolean flags")
    if config["initial"] not in ("applied", "dropped", "pending"):
        raise ValueError("Invalid initial state")
    if config["initial"] == "pending" and config["delay"] < 1:
        raise ValueError("Pending writes require a positive delay")


@dataclass
class _State:
    tick: int
    retries: int
    pending: bool


def _insert(db, slot, revision, digest, key, tick):
    # Decimal text keeps large revisions and simulated times exact in SQLite.
    db.execute(
        "INSERT INTO writes (slot, revision, digest, client_key, committed) VALUES (?, ?, ?, ?, ?)",
        (slot, str(revision), digest, key, str(tick)),
    )


def _commit(db, cfg, tick):
    if (
        cfg["keyed"]
        and db.execute(
            "SELECT 1 FROM writes WHERE client_key = ? LIMIT 1", (cfg["key"],)
        ).fetchone()
    ):
        return
    _insert(db, cfg["slot"], cfg["revision"], cfg["digest"], cfg["key"], tick)


def _matches(db, cfg):
    return db.execute(
        """SELECT committed FROM writes
           WHERE slot = ? AND revision = ? AND digest = ?
           ORDER BY id""",
        (cfg["slot"], str(cfg["revision"]), cfg["digest"]),
    )


def _settle(db, cfg, state):
    if state.pending and state.tick >= cfg["delay"]:
        _commit(db, cfg, cfg["delay"])
        state.pending = False


def _save(db, state):
    db.execute(
        "UPDATE target SET tick = ?, retries = ?, pending = ?",
        (str(state.tick), state.retries, state.pending),
    )


def _snapshot(db, cfg, state):
    return {
        "tick": state.tick,
        "retries": state.retries,
        "commits": [int(row[0]) for row in _matches(db, cfg)],
        "pending": state.pending,
    }


class Target:
    """Each call reads a fresh database transaction, including for resumed runs."""

    def __init__(self, db_path, config):
        _validate(config)
        self._path = os.fspath(db_path)
        if self._path in ("", ":memory:", b"", b":memory:"):
            raise ValueError("Expected a persistent database file")
        encoded = json.dumps(config, sort_keys=True)
        with self._transaction(write=True) as db:
            db.execute(
                """CREATE TABLE IF NOT EXISTS target (
                    id INTEGER PRIMARY KEY CHECK (id = 1),
                    config TEXT NOT NULL, tick TEXT NOT NULL,
                    retries INTEGER NOT NULL, pending INTEGER NOT NULL
                )"""
            )
            saved = db.execute("SELECT config FROM target").fetchone()
            if saved is not None:
                if saved[0] != encoded:
                    raise ValueError("Configuration differs from the stored target")
                return
            db.execute(
                """CREATE TABLE writes (
                    id INTEGER PRIMARY KEY, slot TEXT NOT NULL,
                    revision TEXT NOT NULL, digest TEXT NOT NULL,
                    client_key TEXT NOT NULL, committed TEXT NOT NULL
                )"""
            )
            db.execute(
                "INSERT INTO target VALUES (?, ?, ?, ?, ?)",
                (1, encoded, "0", 0, config["initial"] == "pending"),
            )
            if config["stale"]:
                _insert(
                    db,
                    config["slot"],
                    config["revision"] - 1,
                    "old-" + config["digest"],
                    "old-" + config["key"],
                    0,
                )
            if config["initial"] == "applied":
                _commit(db, config, 0)

    @contextmanager
    def _transaction(self, *, write):
        with closing(sqlite3.connect(self._path, isolation_level=None)) as db, db:
            db.execute("BEGIN IMMEDIATE" if write else "BEGIN")
            yield db

    @staticmethod
    def _load(db):
        config, tick, retries, pending = db.execute(
            "SELECT config, tick, retries, pending FROM target"
        ).fetchone()
        return json.loads(config), _State(int(tick), retries, bool(pending))

    def step(self, action):
        if action not in ("lookup", "audit", "retry", "wait"):
            raise ValueError("Invalid action")
        with self._transaction(write=True) as db:
            cfg, state = self._load(db)
            state.tick += 1
            _settle(db, cfg, state)
            if action == "retry":
                _commit(db, cfg, state.tick)
                state.retries += 1
                result = (
                    "timeout"
                    if cfg["lose_retry"] and state.retries == 1
                    else "accepted"
                )
            elif action == "wait":
                result = "waited"
            elif action == "audit" and not cfg["audit"]:
                result = "unavailable"
            else:
                # Commits are chronological and all rows have the same lag.
                first = _matches(db, cfg).fetchone()
                if action == "audit":
                    result = (
                        "applied"
                        if first
                        else ("open" if state.pending else "rejected")
                    )
                elif first and int(first[0]) + cfg["lag"] <= state.tick:
                    result = "exact"
                else:
                    result = "older" if cfg["stale"] else "empty"
            _save(db, state)
            return result

    def snapshot(self):
        with self._transaction(write=False) as db:
            return _snapshot(db, *self._load(db))

    def finish(self):
        with self._transaction(write=True) as db:
            cfg, state = self._load(db)
            if state.pending:
                state.tick = cfg["delay"]
                _settle(db, cfg, state)
                _save(db, state)
            return _snapshot(db, cfg, state)
