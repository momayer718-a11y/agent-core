"""One local SQLite journal, independent of other tables in the same file.

Bad arguments raise ValueError. Conflict (a ValueError) means stale/future
count or different content under the same key. CorruptJournal means damaged
or incompatible storage. Lock and I/O errors propagate as sqlite3 errors or
OSError. No automatic retries. Example: append(path, 0, "job.1", {"n": 1}).
"""

import hashlib
import json
import re
import sqlite3
import stat
from contextlib import closing, contextmanager
from pathlib import Path
from typing import Iterator

__all__ = ["append", "read", "Conflict", "CorruptJournal"]

_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}")
_TABLE = "corework_journal_v1"
_DDL = (
    f"CREATE TABLE {_TABLE} (seq INTEGER PRIMARY KEY AUTOINCREMENT, "
    "key TEXT NOT NULL UNIQUE, event TEXT NOT NULL, digest TEXT NOT NULL)"
)


class Conflict(ValueError):
    """The request conflicts with committed journal state."""


class CorruptJournal(sqlite3.DatabaseError):
    """SQLite reported damage, or journal invariants do not hold."""


def _file(path: str | Path) -> Path:
    if not isinstance(path, (str, Path)) or str(path) in ("", ":memory:") or "\0" in str(path):
        raise ValueError("expected a local database file path")
    return Path(path).absolute()


def _valid_key(key: object) -> bool:
    return type(key) is str and _ID.fullmatch(key) is not None


def _check_types(value: object) -> None:
    # json.dumps alone also accepts tuples and coerces non-string keys.
    if type(value) is dict:
        for name, item in value.items():
            if type(name) is not str:
                raise ValueError("JSON keys must be strings")
            _check_types(item)
    elif type(value) is list:
        for item in value:
            _check_types(item)
    elif value is not None and type(value) not in (bool, str, int, float):
        raise ValueError("expected JSON values")


def _encode(event: dict) -> str:
    if type(event) is not dict or not event:
        raise ValueError("expected a nonempty JSON object")
    try:
        text = json.dumps(event, sort_keys=True, ensure_ascii=False,
                          allow_nan=False, separators=(",", ":"))
        text.encode("utf-8")
        _check_types(event)
        return text
    except (ValueError, TypeError, OverflowError, RecursionError) as exc:
        raise ValueError("invalid JSON event") from exc


def _digest(seq: int, key: str, text: str) -> str:
    return hashlib.sha256(f"{seq}\n{key}\n{text}".encode("utf-8")).hexdigest()


@contextmanager
def _open(file: Path, mode: str) -> Iterator[sqlite3.Connection]:
    try:
        uri = file.as_uri() + "?mode=" + mode
        with closing(sqlite3.connect(uri, uri=True, isolation_level=None)) as db:
            # Keep malformed TEXT on the same validation path as malformed JSON.
            db.text_factory = lambda raw: raw.decode("utf-8", "surrogateescape")
            db.execute("PRAGMA trusted_schema=OFF")
            if mode == "ro":
                db.execute("PRAGMA query_only=ON")
                db.execute("BEGIN")
            else:
                db.execute("BEGIN IMMEDIATE")
            yield db  # close rolls back if COMMIT was not reached
    except sqlite3.DatabaseError as exc:
        code = getattr(exc, "sqlite_errorcode", 0) & 255
        if code in (sqlite3.SQLITE_CORRUPT, sqlite3.SQLITE_NOTADB, sqlite3.SQLITE_FORMAT):
            raise CorruptJournal("damaged SQLite database") from exc
        raise


def _exists(db: sqlite3.Connection) -> bool:
    objects = db.execute(
        "SELECT type, sql FROM sqlite_master WHERE "
        "(tbl_name=? COLLATE NOCASE OR name=? COLLATE NOCASE) AND sql IS NOT NULL",
        (_TABLE, _TABLE)
    ).fetchall()
    if objects and objects != [("table", _DDL)]:
        raise CorruptJournal("incompatible journal schema")
    return bool(objects)


def _rows(db: sqlite3.Connection) -> Iterator[tuple[int, str, str, dict]]:
    """Check the complete stream and its allocation counter in one snapshot."""
    count = 0
    for seq, key, text, digest in db.execute(
        f"SELECT seq, key, event, digest FROM {_TABLE} ORDER BY seq"
    ):
        count += 1
        if seq != count or not _valid_key(key) or type(text) is not str:
            raise CorruptJournal("invalid sequence or record type")
        try:
            event = json.loads(text)
            if digest != _digest(seq, key, text) or text != _encode(event):
                raise CorruptJournal("inconsistent journal record")
        except (ValueError, RecursionError, OverflowError) as exc:
            raise CorruptJournal("invalid stored event") from exc
        yield seq, key, text, event
    high = db.execute("SELECT seq FROM sqlite_sequence WHERE name=?", (_TABLE,)).fetchall()
    if high != ([(count,)] if count else []):
        raise CorruptJournal("journal count mismatch")


def read(path: str | Path) -> list[dict]:
    """Return one committed snapshot. Missing file or absent table yields [].

    Opens SQLite read-only. WAL mode may require SQLite coordination files.
    """
    file = _file(path)
    try:
        info = file.stat()
    except FileNotFoundError:
        return []
    if not stat.S_ISREG(info.st_mode):
        raise ValueError("expected a regular file")
    with _open(file, "ro") as db:
        if not _exists(db):
            return []
        return [{"seq": seq, "key": key, "event": event}
                for seq, key, _, event in _rows(db)]


def append(path: str | Path, expected: int, key: str, event: dict) -> int:
    """Append at the observed count or return an identical prior entry's seq.

    Compare object keys independent of order. Preserve array order and JSON
    value types. A future count is always a conflict. Requires an existing
    parent directory. A key deduplicates this record only, not external work.
    """
    file = _file(path)
    if type(expected) is not int or expected < 0 or not _valid_key(key):
        raise ValueError("invalid expected count or key")
    text = _encode(event)
    try:
        if not stat.S_ISREG(file.stat().st_mode):
            raise ValueError("expected a regular file")
    except FileNotFoundError:
        if expected:
            raise Conflict("count ahead of journal") from None

    with _open(file, "rw" if expected else "rwc") as db:
        count = 0
        prior = None
        if _exists(db):
            for count, old_key, old_text, _ in _rows(db):
                if old_key == key:
                    prior = (count, old_text)
        else:
            db.execute(_DDL)
        if expected > count:
            raise Conflict("count ahead of journal")
        if prior is not None:
            if prior[1] != text:
                raise Conflict("key already has different content")
            return prior[0]
        if expected != count:
            raise Conflict("stale journal count")
        seq = count + 1
        db.execute(f"INSERT INTO {_TABLE} (seq, key, event, digest) VALUES (?, ?, ?, ?)",
                   (seq, key, text, _digest(seq, key, text)))
        db.execute("COMMIT")
        return seq
