"""SQLite execution ledger for trusted local workers."""

import hashlib
import json
import re
import sqlite3
import time
import uuid
from contextlib import contextmanager
from pathlib import Path


def dump(value):
    return json.dumps(
        value,
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
        allow_nan=False,
    )


def sha(value):
    return hashlib.sha256(dump(value).encode()).hexdigest()


def need(condition, message):
    if not condition:
        raise ValueError(message)


SCHEMA = """
CREATE TABLE IF NOT EXISTS batches(
 id TEXT PRIMARY KEY,spec TEXT,state TEXT,reason TEXT,used INTEGER DEFAULT 0,
 held INTEGER DEFAULT 0,created REAL);
CREATE TABLE IF NOT EXISTS calls(
 batch TEXT,slot TEXT,stage TEXT,role TEXT,rev INTEGER,page INTEGER,attempt TEXT UNIQUE,
 request TEXT,digest TEXT,model TEXT,state TEXT,started REAL,deadline REAL,
 reserve INTEGER,receipt TEXT,finished REAL,PRIMARY KEY(batch,slot,stage,rev,page));
CREATE INDEX IF NOT EXISTS active ON calls(batch,state);
CREATE TABLE IF NOT EXISTS events(batch TEXT,at REAL,action TEXT,detail TEXT);
CREATE TABLE IF NOT EXISTS provider_receipts(
 model TEXT, external_id TEXT, attempt TEXT, PRIMARY KEY(model,external_id));
"""


class Halt(Exception):
    """Dispatch blocked by state, ownership or capacity."""


def event(db, batch, action, **detail):
    db.execute(
        "INSERT INTO events VALUES(?,?,?,?)", (batch, time.time(), action, dump(detail))
    )


def transition(db, batch, state, reason=""):
    db.execute("UPDATE batches SET state=?,reason=? WHERE id=?", (state, reason, batch))
    event(db, batch, state, reason=reason)


class Store:
    def __init__(self, root):
        self.root = Path(root).resolve()
        self.root.mkdir(mode=0o700, parents=True, exist_ok=True)
        self.path = self.root / "agent-core.sqlite"
        with self.tx() as db:
            db.executescript(SCHEMA)
        self.path.chmod(0o600)

    @contextmanager
    def tx(self):
        db = sqlite3.connect(self.path, timeout=30)
        db.row_factory = sqlite3.Row
        try:
            db.execute("BEGIN IMMEDIATE")
            yield db
            db.commit()
        except Exception:
            db.rollback()
            raise
        finally:
            db.close()

    def create(self, batch, spec):
        for key in ("budget", "timeout", "concurrency"):
            need(type(spec[key]) is int and spec[key] > 0, "invalid " + key)
        roles = spec["roles"]
        need(
            isinstance(roles, dict)
            and roles
            and all(
                isinstance(v, str) and v.strip() for pair in roles.items() for v in pair
            ),
            "invalid roles",
        )
        need(re.fullmatch("[a-zA-Z0-9_-]{1,64}", batch), "invalid batch")
        with self.tx() as db:
            old = db.execute("SELECT spec FROM batches WHERE id=?", (batch,)).fetchone()
            if old:
                need(old[0] == dump(spec), "same batch with different scope")
                return False
            db.execute(
                "INSERT INTO batches(id,spec,state,reason,created) VALUES(?,?,?,?,?)",
                (batch, dump(spec), "planned", "", time.time()),
            )
            event(db, batch, "planned", manifest=sha(spec))
            return True

    def get(self, batch):
        with self.tx() as db:
            row = db.execute("SELECT * FROM batches WHERE id=?", (batch,)).fetchone()
            need(row, "unknown batch")
            return dict(dict(row), spec=json.loads(row["spec"]))

    def change(self, batch, action):
        with self.tx() as db:
            row = db.execute(
                "SELECT state FROM batches WHERE id=?", (batch,)
            ).fetchone()
            need(row, "unknown batch")
            state = row[0]
            allowed = {
                "start": ("planned",),
                "pause": ("running",),
                "resume": ("paused",),
                "cancel": ("planned", "running", "paused"),
                "finish": ("running",),
            }
            need(state in allowed.get(action, ()), "invalid transition")
            if action in ("resume", "cancel", "finish"):
                need(
                    not db.execute(
                        "SELECT 1 FROM calls WHERE batch=? AND state!='done'", (batch,)
                    ).fetchone(),
                    "unsettled requests",
                )
            transition(
                db,
                batch,
                {"pause": "paused", "cancel": "cancelled", "finish": "finished"}.get(
                    action, "running"
                ),
            )

    def sweep(self, batch):
        with self.tx() as db:
            n = db.execute(
                "UPDATE calls SET state='unknown' WHERE batch=? AND state='running' AND deadline<=?",
                (batch, time.time()),
            ).rowcount
            if n:
                db.execute(
                    "UPDATE batches SET state='paused',reason='timeout' WHERE id=? AND state='running'",
                    (batch,),
                )
                event(db, batch, "timeout", count=n)
            return n

    def claim(self, batch, spec, request, model, reserve):
        stage = request["stage"]
        need(
            all(
                isinstance(v, str) and v.strip()
                for v in (model, stage, request["slot"])
            ),
            "invalid route",
        )
        need(
            all(
                type(request[k]) is int and request[k] >= 0
                for k in ("revision", "page")
            ),
            "invalid part",
        )
        key = (batch, request["slot"], stage, request["revision"], request["page"])
        digest = sha(request)
        with self.tx() as db:
            job = db.execute("SELECT * FROM batches WHERE id=?", (batch,)).fetchone()
            need(job and job["spec"] == dump(spec), "wrong scope")
            need(stage in spec["roles"], "unknown stage")
            if job["state"] != "running":
                raise Halt(job["state"])
            old = db.execute(
                "SELECT * FROM calls WHERE batch=? AND slot=? AND stage=? AND rev=? AND page=?",
                key,
            ).fetchone()
            if old:
                need(
                    (old["digest"], old["model"]) == (digest, model),
                    "input or route drift",
                )
                if old["state"] != "done":
                    raise Halt("already claimed")
                rec = json.loads(old["receipt"])
                need(
                    rec["digest"] == sha(rec["body"])
                    and rec["body"]["input"] == digest
                    and rec["body"]["model"] == model
                    and rec["body"]["attempt"] == old["attempt"],
                    "bad cached receipt",
                )
                return None, rec["body"]["output"]
            need(type(reserve) is int and reserve >= 0, "invalid reservation")
            if job["used"] + job["held"] + reserve > spec["budget"]:
                transition(db, batch, "paused", "budget exhausted")
                return None, None
            active = db.execute(
                "SELECT count(*) FROM calls WHERE batch=? AND state='running'", (batch,)
            ).fetchone()[0]
            if active >= spec["concurrency"]:
                raise Halt("concurrency limit")
            attempt = uuid.uuid4().hex
            now = time.time()
            db.execute(
                "INSERT INTO calls VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,NULL,NULL)",
                (
                    batch,
                    key[1],
                    stage,
                    spec["roles"][stage],
                    key[3],
                    key[4],
                    attempt,
                    dump(request),
                    digest,
                    model,
                    "running",
                    now,
                    now + spec["timeout"],
                    reserve,
                ),
            )
            db.execute("UPDATE batches SET held=held+? WHERE id=?", (reserve, batch))
            event(db, batch, "claimed", attempt=attempt, reserve=reserve)
            return attempt, None

    def settle(self, batch, attempt, body, *, reconcile=False):
        with self.tx() as db:
            row = db.execute(
                "SELECT * FROM calls WHERE batch=? AND attempt=?", (batch, attempt)
            ).fetchone()
            need(
                row
                and body["attempt"] == attempt
                and body["input"] == row["digest"]
                and body["model"] == row["model"]
                and body.get("output") is not None,
                "receipt binding",
            )
            rec = dump({"body": body, "digest": sha(body)})
            if row["state"] == "done":
                need(row["receipt"] == rec, "conflicting receipt")
                return False
            need(
                reconcile
                == (row["state"] == "unknown" or row["deadline"] <= time.time()),
                "reconciliation required",
            )
            if row["model"] != "local":
                need(
                    all(
                        isinstance(body.get(k), str) and body[k].strip()
                        for k in ("provider_id", "raw_digest")
                    ),
                    "provider evidence missing",
                )
                need(
                    re.fullmatch("[a-f0-9]{64}", body["raw_digest"]),
                    "invalid raw digest",
                )
                db.execute(
                    "INSERT INTO provider_receipts VALUES(?,?,?)",
                    (row["model"], body["provider_id"], attempt),
                )
            cost = body["cost"]
            need(type(cost) is int and 0 <= cost <= row["reserve"], "invalid cost")
            need(
                all(
                    type(body[k]) is int and body[k] >= 0
                    for k in ("input_tokens", "output_tokens")
                ),
                "usage",
            )
            db.execute(
                "UPDATE calls SET state='done',receipt=?,finished=? WHERE attempt=?",
                (rec, time.time(), attempt),
            )
            db.execute(
                "UPDATE batches SET used=used+?,held=held-? WHERE id=?",
                (cost, row["reserve"], batch),
            )
            event(
                db,
                batch,
                "reconciled" if reconcile else "settled",
                attempt=attempt,
                cost=cost,
            )
            return True

    def pending(self, batch):
        with self.tx() as db:
            return [
                dict(row)
                for row in db.execute(
                    "SELECT attempt,slot,stage,role,rev,page,digest,model,state,deadline,reserve FROM calls WHERE batch=? AND state!='done' ORDER BY started",
                    (batch,),
                )
            ]
