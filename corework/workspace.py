"""Small public facade. Only init and commit append local events."""

from pathlib import Path

from . import evidence, journal
from .frontier import locate
from .contract import (
    canonical,
    digest,
    fingerprint,
    identifier,
    parse,
    positive,
    require,
    validate_plan,
)
from .events import History
from .files import database, hash_file, receipt_path
from .impact import impact
from .projection import observe, project
from .witness import compare


def _ack(record, repeat):
    event = record["event"]
    result = event["result"]
    return {
        "seq": record["seq"],
        "key": record["key"],
        "action": event["command"]["action"],
        "replayed": repeat,
        **{k: event["command"][k] for k in ("item", "ticket") if k in event["command"]},
        **(
            {"entry": event["command"]["entry"]}
            if event["command"]["action"] == "collect"
            else {}
        ),
        **{k: result[k] for k in ("state", "revision", "digest") if k in result},
    }


class Workspace:
    """A workspace directory is a trust boundary managed by the host.

    Actor strings describe authenticated roles supplied by the caller. They
    are not credentials. Neither method writes or executes the work product.
    """

    def __init__(self, root, *, since=None):
        self.root = Path(root).resolve()
        self.since = since

    def init(self, plan):
        require(self.since is None, "cannot initialize with a historical checkpoint")
        validate_plan(plan)
        plan = parse(canonical(plan))
        self.root.mkdir(mode=0o700, parents=True, exist_ok=True)
        event = {
            "previous": "0" * 64,
            "command": {"action": "init", "plan": plan},
            "result": {},
        }
        db = database(self.root)
        existing = journal.read(db)
        if existing:
            history = History(existing)
            require(
                history.plan_hash == fingerprint(plan),
                "plan already frozen, choose another root",
            )
            return _ack(existing[0], True)
        seq = journal.append(db, 0, "init", event)
        return _ack({"seq": seq, "key": "init", "event": event}, False)

    def _history(self):
        history = History(journal.read(database(self.root)))
        if self.since is not None:
            require(type(self.since) is str, "expected a checkpoint")
            number, _, anchor = self.since.partition(".")
            require(
                number.isascii()
                and number.isdigit()
                and not number.startswith("0")
                and len(number) <= 19,
                "invalid checkpoint sequence",
            )
            offset = int(number)
            require(
                offset <= history.seq
                and fingerprint(history.records[offset - 1]) == digest(anchor),
                "known checkpoint missing or divergent, reconcile before proceeding",
            )
        return history

    def status(self):
        return self._view(self._history())

    def _view(self, history):
        view, _ = project(self.root, history)
        # Do not issue a verdict across an intervening access or metadata change.
        current = journal.read(database(self.root))
        require(
            len(current) == history.seq and fingerprint(current[-1]) == history.tip,
            "journal changed while checking, refresh the view",
        )
        view["checkpoint"] = f"{history.seq}.{history.tip}"
        return view

    def recover(self):
        """Use the same observations for both the local diagnosis and the dependency graph."""
        history = self._history()
        view = self._view(history)
        graph = {it.spec["id"]: it.spec["depends"] for it in history.items.values()}
        roots = locate(graph, [r["id"] for r in view["rows"] if r["state"] != "verified"])
        observations = view.get("observations", {})
        rows = []
        for row in view["rows"]:
            name = row["id"]
            rows.append(
                {
                    **{k: row[k] for k in ("id", "title", "state", "reason")},
                    "roots": roots[name],
                    "missing": observations.get(name, {}).get("missing", {}),
                }
            )
        return {
            **{k: view[k] for k in ("workspace", "seq", "checkpoint", "summary", "revisions")},
            "version": history.plan["version"],
            "advisory": True,
            "rows": rows,
            "observations": observations,
        }

    def show(self, name):
        """Recover the frozen instructions without consulting an old conversation."""
        history = self._history()
        require(identifier(name) in history.items, "unknown work item")
        item = history.items[name]
        view = self._view(history)
        row = next(row for row in view["rows"] if row["id"] == name)
        return {
            "workspace": history.plan["id"],
            "checkpoint": view["checkpoint"],
            "seq": view["seq"],
            "item": item.spec,
            "state": row["state"],
            "reason": row["reason"],
            "grants": item.grants,
            "parents": {p: history.items[p].spec["artifact"] for p in item.spec["depends"]},
            "submitted_revision": item.revision,
            "submitted_ticket": view["submitted_tickets"].get(name),
            "receipt": (evidence.directory if history.plan["version"] == 2 else receipt_path)(
                name, item.revision
            )
            if item.revision
            else None,
            **(
                {"observation": view["observations"].get(name)}
                if history.plan["version"] == 2
                else {}
            ),
            "next_ticket": view["tickets"].get(name),
        }

    def commit(self, key, command):
        """Record one observation, access change or invalidation. Never run work."""
        identifier(key)
        require(key != "init", "reserved operation key")
        command = parse(canonical(command))
        history = self._history()
        packet = None
        if isinstance(command, dict) and command.get("action") == "collect":
            require(
                "packet" in command and "entry" not in command, "expected an evidence packet"
            )
            packet = command.pop("packet")
            command["entry"] = evidence.compact(history.plan, packet)
        if key in history.by_key:
            old = history.by_key[key]
            require(
                canonical(old["event"]["command"]) == canonical(command),
                "operation key has a different command",
            )
            # Identical retry reports the old acknowledgement, never a new live verdict.
            return _ack(old, True)
        history.authorize(command)
        item = history.items[command["item"]]
        result = {}
        if command["action"] == "submit":
            name = command["item"]
            view, inputs = project(self.root, history)
            require(
                view["tickets"].get(name) == command["ticket"],
                "work is held or ticket has expired, check status again",
            )
            result = {
                "revision": item.revision + 1,
                "digest": hash_file(self.root, item.spec["artifact"]),
                "inputs": inputs[name],
            }
        elif command["action"] == "collect":
            result = evidence.save(self.root, item, packet, command["entry"])
        elif command["action"] == "review":
            result = observe(self.root, history, item)
            require(
                not (
                    item.review
                    and item.review["epoch"] == item.grants["review"]["epoch"]
                    and item.review["state"] == "verified"
                    and result["state"] == "verified"
                    and result["evidence"] == item.review["evidence"]
                ),
                "already reviewed, use verify to check again",
            )
        event = {"previous": history.tip, "command": command, "result": result}
        expected = history.seq
        record = {"seq": expected + 1, "key": key, "event": event}
        history.apply(record)
        number = journal.append(database(self.root), expected, key, event)
        require(number == record["seq"], "unexpected journal sequence")
        return _ack(record, False)

    def impact(self, changed):
        hist = self._history()
        return impact({k: v.spec["depends"] for k, v in hist.items.items()}, changed)

    def explain(self, name):
        hist = self._history()
        require(identifier(name) in hist.items, "unknown work item")
        item = hist.items[name]
        require(item.allows("submit") and item.allows("review"), "access revoked")
        require(item.samples and item.samples[0]["inputs"], "no comparable inputs recorded")
        result = compare(item.samples)
        return {"item": name, "advisory": True, "observed": result}

    def replay(self, at=None):
        """Historical observations only. Never reconstruct current approval from old rows."""
        hist = self._history()
        point = hist.seq if at is None else positive(at)
        require(point <= hist.seq, "no such sequence")
        records = []
        for row in hist.records[:point]:
            cmd = row["event"]["command"]
            ack = _ack(row, False)
            del ack["replayed"]
            records.append(
                {
                    **ack,
                    **{
                        k: cmd[k] for k in ("item", "actor", "permission", "reason") if k in cmd
                    },
                }
            )
        return {
            "workspace": hist.plan["id"],
            "historical": True,
            "at": point,
            "planned": list(hist.items),
            "events": records,
        }
