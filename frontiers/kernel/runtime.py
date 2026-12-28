"""Offline experiment: suspend a question by requesting named capabilities.

One small graph per batch. Only the trusted host owns the Store, current source
manifest, verifier and routing policy. Never run arbitrary effects on replay.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from contextlib import contextmanager
from dataclasses import asdict, dataclass

from agent_core import Store, dump, event, need, sha
from frontiers.context_os import Broker, Denied, Scope, Snapshot
from frontiers.context_os.broker import projection

# This extension owns its graph batches. Direct Store.settle after a timeout
# could otherwise release money while leaving the graph stuck forever. Guard
# only graph-owned batches in a scratch database. The gate is visible only
# inside the same BEGIN IMMEDIATE transaction, never across connections.
_GUARDS = {
    "claim": ("INSERT ON calls", "NEW.batch", "1"),
    "settle": ("UPDATE OF state ON calls", "NEW.batch", "NEW.state='done'"),
    "finish": ("UPDATE OF state ON batches", "NEW.id", "NEW.state='finished'"),
}


class _Bound(Store):
    """Run Store operations in the same transaction as the small graph."""

    def __init__(self, db):
        self.db = db

    @contextmanager
    def tx(self):
        yield self.db


@dataclass(frozen=True)
class Rule:
    role: str
    fields: tuple[str, ...] = ()
    permits: tuple[str, ...] = ()
    required: tuple[str, ...] = ()
    reserve: int = 1
    replay_prefix: bool = False
    opaque: bool = False


@dataclass(frozen=True)
class Turn:
    attempt: str
    name: str
    digest: str
    packet: dict


def _new(version=0):
    return {
        "version": version,
        "wait": [],
        "barriers": [],
        "state": "ready",
        "round": 0,
    }


class Kernel:
    """A bounded list of possible effects, dynamically activated and joined."""

    def __init__(
        self,
        store: Store,
        batch: str,
        rules: dict[str, Rule],
        verify: Callable,
        *,
        policy: str,
        cap=100,
        workers=2,
        timeout=60,
        broker=None,
    ):
        need("root" in rules and bool(policy), "missing contract")
        self.rules = dict(rules)
        self.verify = verify
        for k, r in self.rules.items():
            need(
                bool(k and r.role)
                and type(r.reserve) is int
                and r.reserve >= 0
                and set(r.required) <= set(r.permits) <= self.rules.keys()
                and k not in r.permits
                and not (r.replay_prefix and r.opaque),
                "invalid effect",
            )
        self.store, self.batch = store, batch
        self.broker = broker or Broker()
        self.spec = {
            "budget": cap,
            "concurrency": workers,
            "timeout": timeout,
            "roles": {k: r.role for k, r in rules.items()},
            "policy": policy,
            "plan": sha({k: asdict(r) for k, r in rules.items()}),
        }
        with store.tx() as db:
            db.execute(
                "CREATE TABLE IF NOT EXISTS graphs(batch TEXT PRIMARY KEY, graph TEXT NOT NULL)"
            )
            db.execute("CREATE TABLE IF NOT EXISTS graph_gate(batch TEXT PRIMARY KEY)")
            for action, (operation, owner, predicate) in _GUARDS.items():
                db.execute(f"""
                    CREATE TRIGGER IF NOT EXISTS graph_{action}
                    BEFORE {operation} WHEN {predicate}
                    AND EXISTS (SELECT 1 FROM graphs WHERE batch={owner})
                    AND NOT EXISTS (SELECT 1 FROM graph_gate WHERE batch={owner})
                    BEGIN SELECT RAISE(ABORT, 'use kernel for graph operations'); END
                """)
            ledger = _Bound(db)
            if ledger.create(batch, self.spec):
                ledger.change(batch, "start")
                db.execute(
                    "INSERT INTO graphs VALUES (?,?)",
                    (
                        batch,
                        dump({"nodes": {"root": _new()}, "source": None, "epoch": 0}),
                    ),
                )
            need(
                db.execute("SELECT 1 FROM graphs WHERE batch=?", (batch,)).fetchone(),
                "not a kernel batch",
            )

    @contextmanager
    def _atomic(self, *, mutate=False):
        with self.store.tx() as db:
            row = db.execute(
                "SELECT graph FROM graphs WHERE batch=?", (self.batch,)
            ).fetchone()
            g = json.loads(row[0])
            if mutate:
                db.execute("INSERT INTO graph_gate VALUES (?)", (self.batch,))
            yield g, _Bound(db)
            if mutate:
                db.execute("DELETE FROM graph_gate WHERE batch=?", (self.batch,))
            new = dump(g)
            if new != row[0]:
                db.execute("UPDATE graphs SET graph=? WHERE batch=?", (new, self.batch))

    def _read(self, g, key, manifest=None):
        rule = self.rules[key]
        if not rule.fields:
            return {}, None
        source = g["source"]
        doc = manifest or Snapshot(
            source["tenant"], source["resource"], source["values"], source["sources"]
        )
        grant = Scope(
            doc.tenant,
            rule.role,
            key,
            source["epochs"][rule.role],
            frozenset(source["allow"][rule.role]),
        )
        if manifest is not None:
            # Freshness checks compare dependency versions. Do not populate
            # the data cache or charge an artificial worker read on rebase.
            return {}, projection(grant, doc, rule.fields)[1]
        lease = self.broker.read(grant, doc, rule.fields)
        return dict(lease.values), lease.stamp

    def install(self, doc: Snapshot, allow: dict, *, previous: int):
        """Host-only compare-and-swap. Invalidate changed reads and their consumers."""
        roles = set(self.spec["roles"].values())
        grants = {k: sorted(set(allow.get(k, ()))) for k in roles}
        with self._atomic() as (g, ledger):
            need(
                ledger.get(self.batch)["state"] in ("paused", "running"), "closed graph"
            )
            old = g["source"]
            need(g["epoch"] == previous, "concurrent source update")
            if old:
                need(
                    (old["tenant"], old["resource"]) == (doc.tenant, doc.resource),
                    "scope drift",
                )
            epochs = {
                role: old["epochs"][role] + int(old["allow"][role] != grants[role])
                if old
                else 1
                for role in roles
            }
            source = {
                "tenant": doc.tenant,
                "resource": doc.resource,
                "values": dict(doc.values),
                "sources": dict(doc.sources),
                "epochs": epochs,
                "allow": grants,
            }
            # install() is a host freshness boundary, including for an
            # unchanged manifest if a computation has non-enumerable reads.
            opaque = {name for name in g["nodes"] if self.rules[name].opaque}
            if dump(source) == dump(old) and not opaque:
                return []
            g["source"] = source
            g["epoch"] += 1
            nodes = g["nodes"]
            changed = opaque.copy() if old else set()
            for name, node in nodes.items():
                if "stamp" not in node:
                    continue
                try:
                    _, stamp = self._read(g, name, manifest=doc)
                    if stamp != node["stamp"]:
                        changed.add(name)
                except Denied:
                    changed.add(name)
            local = changed.copy()
            while True:
                more = {
                    k for k, v in nodes.items() if changed.intersection(v["wait"])
                } - changed
                if not more:
                    break
                changed.update(more)
            for key in changed:
                old_node = nodes[key]
                fresh = _new(old_node["version"] + 1)
                # Only for a host-certified pure request producer. A batch of
                # demands is atomic. Preserve requests up to and including the
                # first group whose replies may change, never later decisions.
                if self.rules[key].replay_prefix and key not in local:
                    for i, end in enumerate(old_node["barriers"]):
                        prefix = old_node["wait"][:end]
                        if changed.intersection(prefix):
                            fresh.update(
                                wait=prefix,
                                barriers=old_node["barriers"][: i + 1],
                                round=i + 1,
                                stamp=old_node["stamp"],
                            )
                            break
                nodes[key] = fresh
            # A branch may disappear even if the child read no changed field.
            # An in-flight late failure must not poison the next activation.
            active = self._active(nodes)
            for key, node in nodes.items():
                if key not in active and node["state"] == "running":
                    nodes[key] = _new(node["version"] + 1)
                    changed.add(key)
            event(
                ledger.db,
                self.batch,
                "rebase",
                epoch=g["epoch"],
                invalidated=sorted(changed),
            )
            return sorted(changed)

    @staticmethod
    def _active(nodes):
        def visit(key):
            if key not in live:
                live.add(key)
                for child in nodes[key]["wait"]:
                    visit(child)

        live = set()
        visit("root")
        return live

    def _ready(self, g):
        nodes = g["nodes"]
        return sorted(
            k
            for k in self._active(nodes)
            if nodes[k]["state"] == "ready"
            and all(nodes[c]["state"] == "done" for c in nodes[k]["wait"])
        )

    def inspect(self):
        with self._atomic() as (g, ledger):
            job = ledger.get(self.batch)
            nodes = g["nodes"]
            pending = ledger.pending(self.batch)
            live = self._active(nodes)
            free = max(0, self.spec["concurrency"] - len(pending))
            ready = self._ready(g)[:free]
            root = nodes["root"]
            status = "open"
            if job["state"] != "running":
                status = job["state"]
            elif g["source"] is None:
                status = "needs_source"
            elif any(nodes[k]["state"] == "review" for k in live):
                status = "review"
            elif root["state"] == "done":
                status = "draining" if pending else "proposed"
            elif not ready:
                status = "waiting"
            return {
                "state": status,
                "epoch": g["epoch"],
                "ready": ready if status == "open" else [],
                "used": job["used"],
                "held": job["held"],
                "pending": len(pending),
                "live": sorted(live),
                "reviews": {
                    k: nodes[k]["reason"] for k in live if nodes[k]["state"] == "review"
                },
                "proposal": root.get("answer") if status == "proposed" else None,
            }

    def change(self, action):
        """A finished graph has a verified root and no unsettled receipts."""
        with self._atomic(mutate=True) as (g, ledger):
            if action == "finish":
                need(g["nodes"]["root"]["state"] == "done", "incomplete graph")
            ledger.change(self.batch, action)

    def claim(self, worker_role: str, name: str):
        with self._atomic(mutate=True) as (g, ledger):
            need(ledger.get(self.batch)["state"] == "running", "inactive graph")
            need(g["source"] is not None and name in self._ready(g), "not ready")
            need(
                not any(
                    g["nodes"][k]["state"] == "review" for k in self._active(g["nodes"])
                ),
                "review",
            )
            rule = self.rules[name]
            need(worker_role == rule.role, "route mismatch")
            nodes = g["nodes"]
            node = nodes[name]
            try:
                values, stamp = self._read(g, name)
            except Denied:
                node.update(state="review", reason="denied", stamp="denied")
                return None
            packet = {
                "context": values,
                "answers": {k: nodes[k]["answer"] for k in node["wait"]},
                "available": sorted(set(rule.permits) - set(node["wait"])),
            }
            req = {
                "slot": name,
                "stage": name,
                "page": node["round"],
                "revision": node["version"],
                "stamp": stamp,
                "packet": packet,
                "policy": self.spec["policy"],
            }
            token, _ = ledger.claim(self.batch, self.spec, req, "local", rule.reserve)
            if token is None:
                return None
            node.update(state="running", attempt=token, stamp=stamp)
            # No reference to the database or the full run is given to the worker.
            return Turn(token, name, sha(req), json.loads(dump(packet)))

    def settle(self, turn: Turn, output, cost=1, *, reconcile=False):
        """A receipt can be chargeable yet ineligible to influence the live graph."""
        with self._atomic(mutate=True) as (g, ledger):
            row = ledger.db.execute(
                "SELECT stage,request FROM calls WHERE batch=? AND attempt=?",
                (self.batch, turn.attempt),
            ).fetchone()
            need(row and row["stage"] == turn.name, "wrong capability")
            body = {
                "attempt": turn.attempt,
                "input": turn.digest,
                "model": "local",
                "output": {"value": output},
                "input_tokens": 0,
                "output_tokens": 0,
                "cost": cost,
            }
            if not ledger.settle(self.batch, turn.attempt, body, reconcile=reconcile):
                return "replay"
            nodes = g["nodes"]
            node = nodes[turn.name]
            if node.get("attempt") != turn.attempt:
                event(ledger.db, self.batch, "obsolete", attempt=turn.attempt)
                return "obsolete"
            # Use the recorded packet, never an echoed context.
            packet = json.loads(row["request"])["packet"]
            try:
                result = self._apply(nodes, turn.name, json.loads(dump(output)), packet)
            except Exception as err:  # noqa: BLE001 - never roll back a settled charge on a verifier exception
                # Do not turn a failed application check into a free call.
                node.update(state="review", reason=type(err).__name__)
                result = "review"
            event(ledger.db, self.batch, result, attempt=turn.attempt, node=turn.name)
            return result

    def _apply(self, nodes, name, output, packet):
        node = nodes[name]
        rule = self.rules[name]
        need(isinstance(output, dict) and len(output) == 1, "single effect required")
        if "need" in output:
            asked = output["need"]
            need(
                type(asked) is list
                and asked
                and all(type(k) is str for k in asked)
                and len(set(asked)) == len(asked)
                and set(asked) <= set(packet["available"]),
                "invalid demand",
            )

            examined = set()

            def reaches(k):
                if k in examined:
                    return False
                examined.add(k)
                return k == name or (
                    k in nodes and any(reaches(x) for x in nodes[k]["wait"])
                )

            need(not any(reaches(k) for k in asked), "cycle")
            for k in asked:
                nodes.setdefault(k, _new())
            node["wait"].extend(asked)
            node["barriers"].append(len(node["wait"]))
            node.update(state="ready", round=node["round"] + 1)
            return "suspended"
        need(
            set(output) == {"answer"} and set(rule.required) <= set(node["wait"]),
            "incomplete answer",
        )
        need(self.verify(name, packet, output["answer"]) is True, "unverified")
        node.update(state="done", answer=output["answer"])
        return "accepted"
