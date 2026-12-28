"""One synthetic word-count fixture. No path or credential input."""
from contextlib import closing
import json
from pathlib import Path
import re
import sqlite3
from tempfile import TemporaryDirectory
from unittest.mock import patch
from agent_core import sha
from demo import REQUEST, SPEC, work
from .ledger import claim, start, child


def producer(root, case):
    s = start(root)
    a, _ = claim(s)
    if case == "unknown":
        with patch("agent_core.time.time", return_value=s.pending("b")[0]["deadline"]):
            s.sweep("b")
    else:
        body = work(a, REQUEST)
        if case == "wrong":
            body["output"] = 99
        s.settle("b", a, body)


def reader(path, source, allowed):
    if not allowed:
        return "denied"
    if source is None:
        return "missing"
    with closing(sqlite3.connect(path.as_uri()+"?mode=ro", uri=True)) as db:
        db.row_factory = sqlite3.Row
        r, = db.execute("SELECT calls.*, batches.spec FROM calls JOIN batches ON batch=id")
        if r["state"] != "done":
            return "hold"
        envelope = json.loads(r["receipt"])
        body = envelope["body"]
        if (json.loads(r["spec"]) != SPEC or json.loads(r["request"]) != source or
                sha(source) != r["digest"] or r["digest"] != body["input"] or
                body["model"] != r["model"] or r["model"] != "local" or
                body["attempt"] != r["attempt"] or sha(body) != envelope["digest"]):
            return "binding"
        count = len(re.findall(r"\S+", source["text"]))
        return "review" if body["output"] != count else "agree"


def measure():
    rows = {}
    for case in ("full", "missing", "drift", "revoked", "unknown", "wrong"):
        with TemporaryDirectory() as d:
            child(producer, d, case)
            path = Path(d) / "agent-core.sqlite"
            before = path.read_bytes()
            src = {"missing": None, "drift": dict(REQUEST, text="One new example")}.get(case, REQUEST)
            rows[case] = reader(path, src, case != "revoked")
            if before != path.read_bytes():
                raise RuntimeError("ledger changed")
    return rows


if __name__ == "__main__":
    print(json.dumps(measure()))
