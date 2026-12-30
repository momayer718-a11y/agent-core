"""Reconstruct a bounded, portable room with the existing Core workspace.

The room consists solely of the frozen brief and explicit participant actions.
Never trust a cached decision, accept host paths from a participant, or execute text.
"""

from hashlib import sha256
from pathlib import Path
from unicodedata import category

from corework.contract import (
    canonical,
    digest,
    fields,
    fingerprint,
    identifier,
    line,
    require,
    validate_plan,
)
from corework.files import receipt_path
from corework.workspace import Workspace

from .projection import Projection

FORMAT = "agent-room-1"
MAX_ITEMS = 32
MAX_EVENTS = 128
MAX_TEXT = 16384
MAX_NOTE = 384
VIEWER = "observer"
READS = ("status", "read", "history")
WRITES = ("submit", "review", "reopen")
PARAMS = {
    "status": (),
    "read": ("item",),
    "history": ("item",),
    "submit": ("item", "token", "text"),
    "review": ("item", "token", "digest", "verdict", "feedback"),
    "reopen": ("item", "token", "feedback"),
}


def shared_text(s, limit):
    require(type(s) is str and s.strip() and len(s) <= limit, "empty or oversized shared text")
    require(
        all(c in "\t\n\r" or category(c) not in {"Cc", "Cs"} for c in s),
        "invalid control character",
    )
    return s


def manifest(plan):
    fields(plan, "id", "items")
    rows = plan["items"]
    require(type(rows) is list and 1 <= len(rows) <= MAX_ITEMS, "expected 1 to 32 items")
    actors = set()
    native = []
    for index, r in enumerate(rows):
        fields(r, "id", "title", "by", "to", "after", "brief", "topic")
        identifier(r["topic"])
        actor, receiver = identifier(r["by"]), identifier(r["to"])
        require(
            actor.casefold() != receiver.casefold(), "writer and recipient must be different"
        )
        actors.update((actor, receiver))
        shared_text(r["brief"], MAX_TEXT)
        require(type(r["after"]) is list and len(r["after"]) <= 8, "maximum eight dependencies")
        native.append(
            {
                "id": identifier(r["id"]),
                "title": line(r["title"]),
                "depends": r["after"],
                "target": receiver,
                "inputs": [f"brief-{index}.json"],
                "artifact": f"text-{index}.txt",
            }
        )
    labels = {a.casefold() for a in actors}
    require(
        len(labels) == len(actors) and VIEWER not in labels, "ambiguous or reserved participant"
    )
    spec = {
        "id": identifier(plan["id"]),
        "version": 1,
        "owner": "room-owner",
        "worker": "room-writer",
        "receiver": "room-inbox",
        "items": native,
    }
    validate_plan(spec)
    return spec


def allowed(plan, actor):
    identifier(actor)
    authors = {i["by"] for i in plan["items"]}
    recipients = {i["to"] for i in plan["items"]}
    require(actor in authors | recipients or actor == VIEWER, "unknown participant")
    return (
        READS
        + (("submit",) if actor in authors else ())
        + (("review", "reopen") if actor in recipients else ())
    )


def initial(plan, nonce):
    manifest(plan)
    base = {"schema": FORMAT, "nonce": digest(nonce), "plan": plan}
    return {**base, "events": [], "checkpoint": fingerprint(base)}


def packet(actor, op, args):
    identifier(actor)
    require(type(op) is str and op in PARAMS, "unknown tool")
    fields(args, *PARAMS[op])
    if "item" in args:
        identifier(args["item"])
    if op in WRITES:
        digest(args["token"])
    if op == "submit":
        shared_text(args["text"], MAX_TEXT)
    if op == "review":
        digest(args["digest"])
        require(args["verdict"] in ("accept", "return"), "expected accept or return")
    if op in ("review", "reopen"):
        shared_text(args["feedback"], MAX_NOTE)
    return {"actor": actor, "op": op, "args": args}


class Room:
    """Ephemeral projection over a locked, validated document."""

    def __init__(self, document, root, *, native=False):
        fields(document, "schema", "nonce", "plan", "events", "checkpoint")
        require(document["schema"] == FORMAT, "wrong room format")
        events = document["events"]
        require(type(events) is list and len(events) <= MAX_EVENTS, "excess or invalid events")
        self.root = Path(root)
        self.plan = document["plan"]
        self.doc = initial(self.plan, document["nonce"])
        self.pins = [self.doc["checkpoint"]]
        self.items = {i["id"]: i for i in self.plan["items"]}
        self.outputs = {}
        self.conversations = {k: [] for k in self.items}
        self.replies = {}
        spec = manifest(self.plan)
        self.files = {i["id"]: i["artifact"] for i in spec["items"]}
        self.root.mkdir(parents=True, exist_ok=True)
        self.core = Workspace(root) if native else Projection(self.root)
        self.core.init(spec)
        for r, n in zip(self.plan["items"], spec["items"], strict=True):
            (self.root / n["inputs"][0]).write_bytes(canonical([self.pins[0], r]))
        self._refresh()
        for e in events:
            fields(e, "actor", "op", "args")
            require(type(e["op"]) is str and e["op"] in WRITES, "unexpected event")
            result = self.call(e["actor"], e["op"], e["args"])
            require(not result["replayed"], "repeated event")
        require(
            self.pins[-1] == digest(document["checkpoint"]),
            "room contents and checkpoint disagree",
        )

    def _refresh(self):
        self.view = self.core.status()
        self.rows = {r["id"]: r for r in self.view["rows"]}
        self.verified = set(self.view["summary"]["reusable"])

    def _permission(self, k, who):
        item = self.items[k]
        if item["by"] == who and k in self.view["tickets"]:
            return "submit"
        if item["to"] == who:
            if k in self.view["summary"]["review"]:
                return "review"
            if k in self.verified:
                return "reopen"
        return "read"

    def _token(self, k, who, op):
        return fingerprint([self.pins[-1], k, who, op, self.view["checkpoint"]])

    def _head(self, actor):
        return {
            "room": self.plan["id"],
            "participant": actor,
            "events": len(self.doc["events"]),
            "checkpoint": self.pins[-1],
            "complete": self.view["summary"]["complete"],
        }

    def _summary(self, actor):
        rows = []
        for k, item in self.items.items():
            action = self._permission(k, actor)
            rows.append(
                {
                    **self.rows[k],
                    "by": item["by"],
                    "to": item["to"],
                    "revision": self.view["revisions"][k],
                    "next": action if action in ("submit", "review") else None,
                }
            )
        return {
            **self._head(actor),
            "items": rows,
            "mine": [r["id"] for r in rows if r["next"] is not None],
            "remaining_events": MAX_EVENTS - len(self.doc["events"]),
        }

    def _changed(self, k):
        previous = self.outputs.get(k, {}).get("based_on", {})
        return [
            p
            for p, rev in previous.items()
            if p not in self.verified or self.view["revisions"][p] != rev
        ]

    def _card(self, k, who):
        action = self._permission(k, who)
        spec = self.items[k]
        parents = {x: self.outputs[x] for x in spec["after"] if x in self.verified}
        # Use only live, accepted work on the same topic. Feedback is data, not policy.
        precedents = [
            {**self.conversations[j][-1], "item": j}
            for j, r in self.items.items()
            if j != k and r["topic"] == spec["topic"] and j in self.verified
        ]
        precedents.sort(key=lambda r: r["event"])
        return {
            **self._head(who),
            "task": spec,
            "state": self.rows[k]["state"],
            "reason": self.rows[k]["reason"],
            "action": action,
            "token": self._token(k, who, action) if action in WRITES else None,
            "current": self.outputs.get(k),
            "changed_since_submission": self._changed(k),
            "verified_inputs": parents,
            "missing_inputs": [j for j in spec["after"] if j not in parents],
            "recent": self.conversations[k][-4:],
            "same_topic": precedents[-4:],
        }

    def call(self, who, op, args):
        e = packet(who, op, args)
        require(op in allowed(self.plan, who), "tool unavailable for participant")
        if op == "status":
            return self._summary(who)
        k = args["item"]
        require(k in self.items, "unknown item")
        if op == "read":
            return self._card(k, who)
        if op == "history":
            return {**self._head(who), "item": k, "history": self.conversations[k]}
        token = args["token"]
        if token in self.replies:
            original, res = self.replies[token]
            require(e == original, "this token was used for another request")
            return {
                **res,
                "replayed": True,
                "live": {
                    **self._head(who),
                    "state": self.rows[k]["state"],
                    "revision": self.view["revisions"][k],
                },
            }
        require(len(self.doc["events"]) < MAX_EVENTS, "room event limit reached")
        require(self._permission(k, who) == op, "wrong role or item unavailable, read again")
        require(self._token(k, who, op) == token, "stale or unrelated token, read again")
        self._apply(k, e)
        self._refresh()
        self.doc["events"].append(e)
        self.doc["checkpoint"] = fingerprint([self.pins[-1], e])
        self.pins.append(self.doc["checkpoint"])
        result = {
            **self._head(who),
            "item": k,
            "op": op,
            "replayed": False,
            "state": self.rows[k]["state"],
            "revision": self.view["revisions"][k],
            "digest": self.outputs[k]["digest"],
        }
        self.replies[token] = (e, result)
        return result

    def _apply(self, k, e):
        n = len(self.doc["events"]) + 1
        op, a = e["op"], e["args"]
        entry = {"event": n, "actor": e["actor"], "op": op}
        key = f"e{n}." + fingerprint(e)[:48]
        if op == "submit":
            data = a["text"].encode("utf-8")
            (self.root / self.files[k]).write_bytes(data)
            ack = self.core.commit(
                key,
                {
                    "action": "submit",
                    "actor": "room-writer",
                    "item": k,
                    "ticket": self.view["tickets"][k],
                },
            )
            require(ack["digest"] == sha256(data).hexdigest(), "unexpected work digest")
            self.outputs[k] = {
                "text": a["text"],
                "based_on": {p: self.view["revisions"][p] for p in self.items[k]["after"]},
                "revision": ack["revision"],
                "digest": ack["digest"],
            }
        else:
            entry["feedback"] = a["feedback"]
            if op == "review":
                require(
                    a["digest"] == self.outputs[k]["digest"],
                    "receipt does not match submitted text",
                )
                require(
                    a["verdict"] == "return" or not self._changed(k),
                    "upstream changed since submission, return the outdated text first",
                )
                entry["verdict"] = a["verdict"]
                revision = self.view["revisions"][k]
                # Receipt attests only to an explicit in-room response. No external delivery.
                proof = {
                    "workspace": self.plan["id"],
                    "ticket": self.view["submitted_tickets"][k],
                    "records": [
                        {
                            "id": k,
                            "target": self.items[k]["to"],
                            "origin": "room-inbox",
                            "revision": revision,
                            "digest": a["digest"],
                        }
                    ],
                }
                p = self.root / receipt_path(k, revision)
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_bytes(canonical(proof))
                ack = self.core.commit(
                    key,
                    {
                        "action": "review",
                        "actor": "room-inbox",
                        "item": k,
                        "at": self.view["seq"],
                    },
                )
                require(ack["state"] == "verified", "receipt could not be verified")
            if op == "reopen" or a["verdict"] == "return":
                self.core.commit(
                    key + "-r",
                    {
                        "action": "invalidate",
                        "item": k,
                        "actor": "room-owner",
                        "at": self.view["seq"] + (op == "review"),
                        "reason": f"reviewer requested update in event {n}",
                    },
                )
        self.conversations[k].append(
            {
                **entry,
                "revision": self.outputs[k]["revision"],
                "digest": self.outputs[k]["digest"],
            }
        )
