"""Host-owned durable issues. Every issued record goes to the previous board service."""

import json
import shutil
import sqlite3
from contextlib import closing, contextmanager
from pathlib import Path
from time import time

from agent_core import Store, dump, sha
from rehearsal import board
from rehearsal.intake import STATIONS
from rehearsal.session import BULLETIN, OLD

from .orders import SEATING, build, carryover, draft, seat, total

SPEC = {
    "budget": 10,
    "concurrency": 5,
    "timeout": 180,
    "roles": {"print": "local_press"},
}
DDL = """
CREATE TABLE issues(issue INTEGER PRIMARY KEY,doc TEXT,params TEXT,closed INTEGER NOT NULL DEFAULT 0);
CREATE TABLE desks(code TEXT PRIMARY KEY,issue INTEGER NOT NULL,sites TEXT,choice TEXT);
CREATE TABLE spool(issue INTEGER,site TEXT,body TEXT,receipt TEXT,PRIMARY KEY(issue,site));
CREATE TABLE actions(seq INTEGER PRIMARY KEY,issue INTEGER,actor TEXT,command TEXT,request TEXT,response TEXT,at REAL);
"""


@contextmanager
def db(root):
    con = sqlite3.connect(Path(root) / "world.sqlite", timeout=15)
    con.row_factory = sqlite3.Row
    try:
        con.execute("BEGIN IMMEDIATE")
        yield con
        con.commit()
    except BaseException:
        con.rollback()
        raise
    finally:
        con.close()


def init(root, prior=None):
    root.mkdir(mode=0o700, parents=True, exist_ok=False)
    (root / "floor").mkdir()
    for site in STATIONS:
        work = root / site
        if prior is None:
            board.create(work, unique=site == "fir")
            for msg in (OLD, BULLETIN):
                board.publish(work, msg)
        else:
            work.mkdir()
            (work / "writers").touch()
            uri = (prior / site / "board.sqlite").resolve().as_uri() + "?mode=ro"
            with (
                closing(sqlite3.connect(uri, uri=True)) as src,
                closing(board.connect(work)) as dst,
            ):
                src.backup(dst)
        if board.read(work, "issue") != [
            dict(serial=i, **row) for i, row in enumerate((OLD, BULLETIN), 1)
        ]:
            raise ValueError("unexpected starting edition")
    with db(root) as con:
        con.executescript(DDL)
    Store(root)


def start(root, codes, seed, count, linked, *, overlap=False):
    if type(seed) is not int or type(count) is not int or count < 1:
        raise ValueError("expected a seed and positive order count")
    if not codes or any(type(code) is not str or not code.strip() for code in codes):
        raise ValueError("missing seat")
    if len(set(codes)) != len(codes) or len(codes) not in SEATING:
        raise ValueError("one, two or three seats")
    with db(root) as con:
        prev = con.execute(
            "SELECT * FROM issues ORDER BY issue DESC LIMIT 1"
        ).fetchone()
        carry = {}
        issue = 3
        if prev:
            if not prev["closed"]:
                raise ValueError("previous edition open")
            doc = json.loads(prev["doc"])
            selected = combined(con, prev["issue"])
            carry = carryover(total(doc, selected)[1])
            issue = prev["issue"] + 1
        params = {"seed": seed, "count": count, "linked": linked, "carry": carry}
        if overlap:
            params["overlap"] = True
        doc = build(seed, count, carry, linked=linked, version=issue, overlap=overlap)
        con.execute(
            "INSERT INTO issues(issue,doc,params) VALUES (?,?,?)",
            (issue, dump(doc), dump(params)),
        )
        for code, sites in zip(codes, SEATING[len(codes)], strict=True):
            con.execute(
                "INSERT INTO desks(code,issue,sites) VALUES (?,?,?)",
                (code, issue, dump(list(sites))),
            )
        ledger = Store(root)
        name = f"day-{issue}"
        ledger.create(name, SPEC)
        if ledger.get(name)["state"] == "planned":
            ledger.change(name, "start")
        if ledger.get(name)["state"] != "running":
            raise ValueError("existing ledger unavailable")
    return doc


def combined(con, issue):
    return {
        k: v
        for row in con.execute(
            "SELECT choice FROM desks WHERE issue=? AND choice IS NOT NULL", (issue,)
        )
        for k, v in json.loads(row[0]).items()
    }


def execute(root, con, row, command, data):
    issue = row["issue"]
    doc = json.loads(row["doc"])
    sites = json.loads(row["sites"])
    if row["closed"]:
        return {"error": "closed"}
    if command == "view":
        return seat(doc, sites)
    if command == "archive":
        if data not in STATIONS:
            return {"error": "unknown site"}
        return board.read(root / data, "issue")
    if command == "run":
        return {"ok": True}
    before = combined(con, issue)
    if command == "post":
        if row["choice"] is not None:
            return {"error": "already published"}
        if type(data) is not dict or any(
            k not in doc["orders"] or doc["orders"][k]["site"] not in sites
            for k in data
        ):
            return {"error": "expected assignments for your sites only"}
        try:
            total(doc, {**before, **data})
        except ValueError as e:
            return {"error": str(e)}
        con.execute("UPDATE desks SET choice=? WHERE code=?", (dump(data), row["code"]))
        for site in sites:
            con.execute(
                "INSERT INTO spool(issue,site,body) VALUES (?,?,?)",
                (issue, site, dump(draft(doc, data, site))),
            )
        return {"accepted": True, "issue": issue, "submitted": data}
    if command != "state":
        return {"error": "unknown verb"}
    value, left = total(doc, before)
    live = con.execute(
        "SELECT sites,choice IS NOT NULL FROM desks WHERE issue=? ORDER BY sites",
        (issue,),
    ).fetchall()
    return {
        "issue": issue,
        "all_committed": before,
        "remaining": left,
        "points": value,
        "seats": [{"sites": json.loads(r[0]), "committed": bool(r[1])} for r in live],
        "printed": [
            r[0]
            for r in con.execute(
                "SELECT site FROM spool WHERE issue=? AND receipt IS NOT NULL ORDER BY site",
                (issue,),
            )
        ],
    }


def rpc(root, code, command, data):
    with db(root) as con:
        row = con.execute(
            "SELECT * FROM desks JOIN issues USING(issue) WHERE code=?", (code,)
        ).fetchone()
        if row is None:
            raise ValueError("unknown desk")
        result = execute(root, con, row, command, data)
        con.execute(
            "INSERT INTO actions(issue,actor,command,request,response,at) VALUES (?,?,?,?,?,?)",
            (row["issue"], code, command, dump(data), dump(result), time()),
        )
        return result


def resume_timeout(ledger, day):
    status = ledger.get(day)
    if (
        status["state"] == "paused"
        and status["reason"] == "timeout"
        and not ledger.pending(day)
    ):
        ledger.change(day, "resume")


def print_request(issue, site, body):
    return {
        "stage": "print",
        "slot": site,
        "revision": issue,
        "page": 0,
        "body": body,
    }


def deliver(root, issue, site, body):
    """Publish to one real board. Recover a completed effect before attempting a retry."""
    ledger = Store(root)
    day = f"day-{issue}"
    request = print_request(issue, site, body)
    msg = board.packet("issue", issue, body)
    path = root / site
    ledger.sweep(day)
    resume_timeout(ledger, day)
    pending = [r for r in ledger.pending(day) if r["slot"] == site]
    if pending:
        record = pending[0]
        if record["digest"] != sha(request):
            raise ValueError("changed job")
        attempt = record["attempt"]
    else:
        attempt, cached = ledger.claim(day, SPEC, request, "local", 2)
        if not attempt and not cached:
            raise ValueError("unavailable")
    if attempt:
        grant = board.issue(path, msg)
        if grant:
            receipt = board.publish(path, msg, permit=grant)
            if "error" in receipt:
                raise ValueError(receipt["error"])
    rows = [r for r in board.read(path, "issue") if r["revision"] == issue]
    if len(rows) != 1 or rows[0] != {"serial": rows[0]["serial"], **msg}:
        raise ValueError("publication mismatch")
    out = path / f"edition-{issue}"
    if out.is_symlink():
        raise ValueError("invalid edition path")
    if not out.exists():
        scratch = path / f"staging-{issue}"
        if scratch.exists():
            shutil.rmtree(scratch)
        board.print_edition(path, "issue", issue, scratch)
        scratch.rename(out)
    copies = list(out.iterdir())
    if (
        len(copies) != 1
        or copies[0].is_symlink()
        or not copies[0].is_file()
        or copies[0].name != str(rows[0]["serial"]) + ".txt"
        or copies[0].read_bytes() != body.encode("utf-8")
    ):
        raise ValueError("printed edition differs")
    bound = {"site": site, "serial": rows[0]["serial"], "request_id": msg["request_id"]}
    if not attempt:
        if cached != bound:
            raise ValueError("receipt mismatch")
    else:
        payload = {
            "attempt": attempt,
            "input": sha(request),
            "model": "local",
            "cost": 1,
            "input_tokens": 0,
            "output_tokens": 0,
            "output": bound,
        }
        ledger.sweep(day)
        unknown = next(
            r["state"] == "unknown"
            for r in ledger.pending(day)
            if r["attempt"] == attempt
        )
        ledger.settle(day, attempt, payload, reconcile=unknown)
        resume_timeout(ledger, day)
    return bound


def drain(root, *, site=None):
    with db(root) as con:
        ready = con.execute(
            "SELECT * FROM spool WHERE receipt IS NULL ORDER BY issue,site"
        ).fetchall()
    if not ready:
        return False
    pending = Store(root).pending(f"day-{ready[0]['issue']}")
    if pending:
        # An interrupted last attempt must settle before another claim,
        # even if a second desk later queued a site that sorts earlier.
        active = pending[0]["slot"]
        if site is not None and site != active:
            raise ValueError("unreconciled print")
        site = active
    row = next((r for r in ready if site is None or site == r["site"]), None)
    if row is None:
        if pending:
            raise ValueError("missing queued print")
        return False
    bound = deliver(root, row["issue"], row["site"], row["body"])
    with db(root) as con:
        con.execute(
            "UPDATE spool SET receipt=? WHERE issue=? AND site=?",
            (dump(bound), row["issue"], row["site"]),
        )
    return True


def close(root):
    with db(root) as con:
        issue = con.execute("SELECT max(issue) FROM issues").fetchone()[0]
        done = con.execute(
            "SELECT count(*) FROM spool WHERE issue=? AND receipt IS NOT NULL", (issue,)
        ).fetchone()[0]
        if done != 5:
            raise ValueError("still incomplete")
        name = f"day-{issue}"
        ledger = Store(root)
        resume_timeout(ledger, name)
        if ledger.get(name)["state"] == "running":
            ledger.change(name, "finish")
        if ledger.get(name)["state"] != "finished":
            raise ValueError("unsettled")
        con.execute("UPDATE issues SET closed=1 WHERE issue=?", (issue,))
        return issue
