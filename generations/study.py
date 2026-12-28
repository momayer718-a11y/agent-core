"""Checkpoint sealed rounds and make blank-floor controls from quiescent records."""

import hashlib
import json
import shutil
import sqlite3
from contextlib import closing

from agent_core import Store, dump, sha
from rehearsal import board
from rehearsal.intake import STATIONS

from . import city, host
from .orders import draft, total


def inventory(floor):
    paths = {}
    for f in sorted(floor.rglob("*")):
        if f.is_symlink():
            raise ValueError("unexpected link")
        if not f.is_file() or f == floor / "desk":
            continue
        data = f.read_bytes()
        paths[f.relative_to(floor).as_posix()] = {
            "sha256": hashlib.sha256(data).hexdigest(),
            "size": len(data),
        }
    return paths


def check_print_ledger(root, issue, bodies, received):
    store = Store(root)
    day = f"day-{issue}"
    ledger = store.get(day)
    if (ledger["state"], ledger["held"], ledger["used"]) != (
        "finished",
        0,
        5,
    ) or ledger["spec"] != city.SPEC:
        raise ValueError("ledger")
    with store.tx() as con:
        calls = con.execute("SELECT * FROM calls WHERE batch=?", (day,)).fetchall()
    if len(calls) != len(STATIONS) or {c["slot"] for c in calls} != set(STATIONS):
        raise ValueError("print attempts differ")
    for row in calls:
        site = row["slot"]
        request = city.print_request(issue, site, bodies[site])
        expected = {
            "attempt": row["attempt"],
            "input": sha(request),
            "model": "local",
            "cost": 1,
            "input_tokens": 0,
            "output_tokens": 0,
            "output": received[site],
        }
        if (
            row["request"] != dump(request)
            or row["digest"] != sha(request)
            or row["receipt"] != dump({"body": expected, "digest": sha(expected)})
            or (
                row["rev"],
                row["page"],
                row["stage"],
                row["role"],
                row["reserve"],
                row["model"],
                row["state"],
            )
            != (issue, 0, "print", "local_press", 2, "local", "done")
        ):
            raise ValueError("unbound ledger receipt")


def inspect(root, issue):
    with city.db(root) as con:
        row = con.execute("SELECT * FROM issues WHERE issue=?", (issue,)).fetchone()
        if row is None or not row["closed"]:
            raise ValueError("not sealed")
        params = json.loads(row["params"])
        doc = json.loads(row["doc"])
        plan = city.combined(con, issue)
        seats = {
            s["code"]: json.loads(s["sites"])
            for s in con.execute("SELECT * FROM desks WHERE issue=?", (issue,))
        }
        actions = []
        for record in con.execute(
            "SELECT * FROM actions WHERE issue=? ORDER BY seq", (issue,)
        ):
            actor, cmd = record["actor"], record["command"]
            args = json.loads(record["request"])
            reply = json.loads(record["response"])
            if reply == {"error": "closed"}:
                continue
            actions.append([actor, cmd, args, sha(reply)])
        bodies = {
            s["site"]: s["body"]
            for s in con.execute("SELECT * FROM spool WHERE issue=?", (issue,))
        }
        received = {
            s["site"]: json.loads(s["receipt"])
            for s in con.execute("SELECT * FROM spool WHERE issue=?", (issue,))
        }
    if set(received) != set(STATIONS):
        raise ValueError("incomplete")
    traces = {}
    for site in STATIONS:
        item = board.read(root / site, "issue")
        if [r["revision"] for r in item] != list(range(1, len(item) + 1)) or len(
            item
        ) < issue:
            raise ValueError("missing, out of order or repeated edition")
        expected = dump(draft(doc, plan, site))
        post = item[issue - 1]
        docs = list((root / site / f"edition-{issue}").iterdir())
        if (
            bodies[site] != expected
            or (root / site / f"edition-{issue}").is_symlink()
            or len(docs) != 1
            or not docs[0].is_file()
            or docs[0].is_symlink()
            or docs[0].name != f"{post['serial']}.txt"
            or docs[0].read_bytes() != expected.encode("utf-8")
            or post
            != dict(serial=post["serial"], **board.packet("issue", issue, expected))
            or received[site]
            != {
                "site": site,
                "serial": post["serial"],
                "request_id": post["request_id"],
            }
        ):
            raise ValueError("receipt or file mismatch")
        traces[site] = sha(post)
    check_print_ledger(root, issue, bodies, received)
    score, left = total(doc, plan)
    return {
        "issue": issue,
        "params": params,
        "seats": seats,
        "spec": sha(doc),
        "plan": plan,
        "score": score,
        "left": left,
        "actions": actions,
        "editions": traces,
    }


def write(path, value):
    if path.exists():
        raise ValueError("would overwrite snapshot")
    path.write_text(
        json.dumps(value, indent=2, sort_keys=True, ensure_ascii=False) + "\n",
        encoding="utf8",
    )


def seal(root, out):
    issue = city.close(root)
    result = inspect(root, issue)
    out.mkdir(mode=0o700)
    result["files"] = inventory(root / "floor")
    for filename in result["files"]:
        dest = out / "files" / filename
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(root / "floor" / filename, dest)
    write(out / "evidence.json", result)
    return result


def copy_db(src, dst):
    uri = src.resolve().as_uri() + "?mode=ro"
    with (
        closing(sqlite3.connect(uri, uri=True)) as original,
        closing(sqlite3.connect(dst)) as copy,
    ):
        original.backup(copy)


def replicate(root, other, *, empty=True):
    """Called only after all prior issues close and before the next one opens."""
    with city.db(root) as con:
        if con.execute("SELECT 1 FROM issues WHERE closed=0").fetchone():
            raise ValueError("in-flight issue")
        i = con.execute("SELECT max(issue) FROM issues").fetchone()[0]
    other.mkdir(mode=0o700)
    for db_name in ("world.sqlite", "agent-core.sqlite"):
        copy_db(root / db_name, other / db_name)
    for site in STATIONS:
        (other / site).mkdir()
        (other / site / "writers").touch()
        copy_db(root / site / "board.sqlite", other / site / "board.sqlite")
        for path in (root / site).glob("edition-*"):
            shutil.copytree(path, other / site / path.name)
    if empty:
        (other / "floor").mkdir()
    else:
        shutil.copytree(root / "floor", other / "floor")
    host.install(other)
    if i is not None and inspect(root, i) != inspect(other, i):
        raise ValueError("copy changed observed history")
