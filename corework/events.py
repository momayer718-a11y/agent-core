"""Fold recorded facts without consulting current files or invoking workers."""

from dataclasses import dataclass, field

from .authority import check
from .contract import (
    digest,
    fields,
    fingerprint,
    identifier,
    line,
    positive,
    require,
    validate_plan,
)

ROLES = {"submit": "worker", "review": "receiver"}
CONFIG = {"grant", "revoke", "invalidate"}


@dataclass
class Item:
    spec: dict
    grants: dict
    revision: int = 0
    invalidated: int = 0
    submission: dict | None = None
    review: dict | None = None
    approval: str | None = None
    samples: list = field(default_factory=list)

    def allows(self, action, actor=None):
        current = self.grants[action]
        return check(
            [current],
            current["principal"] if actor is None else actor,
            action,
            self.spec["id"],
            current["epoch"],
        )["allowed"]


def _grant(plan, item, action):
    return {
        "action": action,
        "item": item,
        "epoch": 1,
        "active": True,
        "principal": plan[ROLES[action]],
    }


def _validate_command(cmd):
    require(type(cmd) is dict and isinstance(cmd.get("action"), str), "invalid command")
    op = cmd["action"]
    if op == "init":
        fields(cmd, "action", "plan")
        return
    common = ["action", "item", "actor"]
    identifier(cmd.get("actor"))
    identifier(cmd.get("item"))
    if op == "submit":
        fields(cmd, *common, "ticket")
        digest(cmd["ticket"])
    elif op == "review":
        fields(cmd, *common, "at")
        positive(cmd["at"])
    elif op in CONFIG:
        fields(cmd, *common, "at", "reason", *([] if op == "invalidate" else ["permission"]))
        positive(cmd["at"])
        line(cmd["reason"])
        if op != "invalidate":
            require(cmd["permission"] in ("submit", "review"), "invalid permission")
    else:
        raise ValueError("unsupported action")


class History:
    """The command and observed result share one journal transaction.

    Access generations are themselves events. A concurrent change races the
    same expected sequence as a submission or review, not a separate SQL read.
    """

    def __init__(self, records):
        require(records, "uninitialized workspace")
        self.records = []
        self.by_key = {}
        self.plan = None
        self.items = {}
        self.tip = "0" * 64
        for row in records:
            self.apply(row)

    @property
    def seq(self):
        return len(self.records)

    def authorize(self, cmd):
        _validate_command(cmd)
        op = cmd["action"]
        if op == "init":
            require(self.seq == 0, "workspace already initialized")
            return
        require(self.seq and cmd["item"] in self.items, "unknown work item")
        require("at" not in cmd or cmd["at"] == self.seq, "stale view, check status again")
        item = self.items[cmd["item"]]
        if op in CONFIG:
            require(cmd["actor"] == self.plan["owner"], "owner required")
            if op in ("grant", "revoke"):
                require(
                    item.grants[cmd["permission"]]["active"] != (op == "grant"),
                    "access already in requested state",
                )
        else:
            require(item.allows(op, cmd["actor"]), "wrong actor or revoked permission")

    def scope(self, item, inputs):
        return {
            "plan": self.plan_hash,
            "item": item.spec["id"],
            "revision": item.revision + 1,
            "invalidation": item.invalidated,
            "worker_epoch": item.grants["submit"]["epoch"],
            "receiver_epoch": item.grants["review"]["epoch"],
            "inputs": inputs,
            "parents": {p: self.items[p].approval for p in item.spec["depends"]},
        }

    def _init(self, cmd):
        self.plan = cmd["plan"]
        self.order = validate_plan(self.plan)
        self.plan_hash = fingerprint(self.plan)
        self.items = {
            row["id"]: Item(row, {a: _grant(self.plan, row["id"], a) for a in ROLES})
            for row in self.plan["items"]
        }

    def _submit(self, item, cmd, data):
        fields(data, "revision", "digest", "inputs")
        require(item.allows("review"), "no active receiver")
        require(positive(data["revision"]) == item.revision + 1, "bad submission revision")
        digest(data["digest"])
        hashes = data["inputs"]
        require(
            type(hashes) is list
            and len(hashes) == len(item.spec["inputs"]) + len(item.spec.get("watch", [])),
            "incomplete inputs",
        )
        required = len(item.spec["inputs"])
        for i, h in enumerate(hashes):
            if i < required or h != "absent":
                digest(h)
        require(not item.submission or item.approval, "prior effect unresolved")
        scope = self.scope(item, hashes)
        require(
            all(scope["parents"].values()) and cmd["ticket"] == fingerprint(scope),
            "invalid work ticket",
        )
        item.submission = {**data, "scope": scope}
        item.review = None
        item.approval = None
        item.revision += 1
        # Names are positional and stable under the fixed plan. Only content is compared.
        inputs = {f"file{i}": h for i, h in enumerate(hashes[:required], 1)}
        inputs.update({f"watch{i}": h for i, h in enumerate(hashes[required:], 1)})
        inputs.update(
            {
                f"dep{i}": self.items[p].submission["digest"]
                for i, p in enumerate(item.spec["depends"], 1)
            }
        )
        item.samples.append(
            {"run": f"r{item.revision}", "inputs": inputs, "output": data["digest"]}
        )

    def _review(self, item, data):
        fields(data, "revision", "state", "evidence")
        require(
            item.submission and positive(data["revision"]) == item.revision,
            "no matching submission",
        )
        require(data["state"] in ("verified", "unknown", "conflict"), "bad evidence state")
        if data["evidence"] is None:
            require(data["state"] != "verified", "absent evidence cannot verify a result")
        else:
            digest(data["evidence"])
        item.review = {**data, "epoch": item.grants["review"]["epoch"]}
        # Equal event numbers in two copies may refer to different work.
        # Include the upstream scope recursively via the parent's fixed-size stamp.
        item.approval = (
            fingerprint(
                {
                    "seq": self.seq + 1,
                    "submission": item.submission,
                    "review": item.review,
                }
            )
            if data["state"] == "verified"
            else None
        )

    def apply(self, record):
        fields(record, "seq", "key", "event")
        require(positive(record["seq"]) == self.seq + 1, "journal sequence gap")
        key = identifier(record["key"])
        require(key not in self.by_key, "duplicate operation key")
        event = record["event"]
        fields(event, "previous", "command", "result")
        require(event["previous"] == self.tip, "journal history mismatch")
        cmd, data = event["command"], event["result"]
        self.authorize(cmd)
        op = cmd["action"]
        require((key == "init") == (op == "init"), "reserved initialization key")
        if op not in ROLES:
            fields(data)
        if op == "init":
            self._init(cmd)
        else:
            item = self.items[cmd["item"]]
            if op == "submit":
                self._submit(item, cmd, data)
            elif op == "review":
                self._review(item, data)
            elif op == "invalidate":
                item.invalidated = self.seq + 1
            else:
                grant = item.grants[cmd["permission"]]
                grant["epoch"] += 1
                grant["active"] = op == "grant"
        self.by_key[key] = record
        self.records.append(record)
        self.tip = fingerprint(record)
