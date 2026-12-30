"""Read execution coverage in a legacy Store. No work result is accepted here."""

import json
import sqlite3
from contextlib import closing
from pathlib import Path

from agent_core import dump, sha

from .contract import identifier, require


def _settled(row):
    try:
        doc = json.loads(row["receipt"])
        request = json.loads(row["request"])
        body = doc["body"]
        return (
            dump(doc) == row["receipt"]
            and dump(request) == row["request"]
            and sha(request) == row["digest"] == body["input"]
            and doc["digest"] == sha(body)
            and body.get("output") is not None
            and body["attempt"] == row["attempt"]
            and body["model"] == row["model"]
            and request["slot"] == row["slot"]
            and request["stage"] == row["stage"]
            and type(request["revision"]) is int
            and request["revision"] == row["rev"]
            and type(request["page"]) is int
            and request["page"] == row["page"]
        )
    except (KeyError, TypeError, ValueError, AttributeError, RecursionError):
        return False


def coverage(path, planned, batch, stage, revision=1, page=0):
    """One explicit (batch, stage, revision, page) slice, one slot per item."""
    require(
        isinstance(planned, list)
        and planned
        and len({identifier(i) for i in planned}) == len(planned),
        "invalid inventory",
    )
    require(all(type(n) is int and n >= 0 for n in (revision, page)), "invalid ledger slice")
    identifier(batch)
    identifier(stage)
    path = Path(path)
    require(path.is_file() and not path.is_symlink(), "missing ledger")
    with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA query_only=ON")
        db.execute("PRAGMA trusted_schema=OFF")
        db.execute("BEGIN")
        row = db.execute("SELECT state FROM batches WHERE id=?", (batch,)).fetchone()
        require(row is not None, "unknown batch")
        jobs = db.execute(
            "SELECT * FROM calls WHERE batch=? AND stage=? AND rev=? AND page=?",
            (batch, stage, revision, page),
        ).fetchall()
    slots = {r["slot"]: r for r in jobs}
    require(len(slots) == len(jobs), "duplicate execution slots")
    result = {
        "batch": batch,
        "stage": stage,
        "revision": revision,
        "page": page,
        "batch_state": row["state"],
        "settled": [],
        "missing": [],
        "unsettled": [],
        "invalid": [],
        "unexpected": sorted(identifier(k) for k in slots.keys() - set(planned)),
    }
    for name in planned:
        job = slots.get(name)
        if not job:
            kind = "missing"
        elif job["state"] in ("unknown", "running"):
            kind = "unsettled"
        else:
            kind = "settled" if job["state"] == "done" and _settled(job) else "invalid"
        result[kind].append(name)
    result["execution_covered"] = (
        len(result["settled"]) == len(planned) and not result["unexpected"]
    )
    return result
