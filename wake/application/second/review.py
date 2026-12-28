"""Read one frozen, trusted synthetic snapshot. No ledger writer or execution API."""
from contextlib import closing
from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
import re
import sqlite3


@dataclass(frozen=True)
class Decision:
    state: str
    reason: str
    reference: int | None = None

    @property
    def execute(self):
        return False


def canonical(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False,
                      separators=(",", ":"), allow_nan=False)


def digest(value):
    return hashlib.sha256(canonical(value).encode()).hexdigest()


def unique(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("duplicate key")
    return result


def load(path):
    return json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique)


def ledger(root):
    # Closed, journal-free synthetic database, never a live SQLite file.
    uri = (root / "agent-core.sqlite").as_uri() + "?mode=ro&immutable=1"
    with closing(sqlite3.connect(uri, uri=True)) as db:
        db.row_factory = sqlite3.Row
        row, = db.execute(
            "SELECT c.*,b.spec,b.state AS job_state,b.used,b.held FROM calls c "
            "JOIN batches b ON c.batch=b.id"
        )
        links = list(map(tuple, db.execute(
            "SELECT model,external_id,attempt FROM provider_receipts"
        )))
        return row, links


def supports(ticket, view):
    unknown = False
    pins = ticket["pins"]
    if not pins or not set(pins) <= {"A", "B"}:
        return Decision("S", "pins")
    for name, version in pins.items():
        source = view["sources"].get(name)
        if source is None:
            unknown = True
            continue
        if type(version) is not int or version < 1 or type(source["active"]) is not bool:
            return Decision("S", "malformed")
        if (source["active"] and type(source["version"]) is int
                and source["version"] == version
                and source["text"] == ticket["request"]["text"]):
            return None
    return Decision("U", "missing_source") if unknown else Decision("S", "unsupported")


def review(snapshot: Path) -> Decision:
    """Only the synthetic host can supply this directory and the current policy."""
    root = snapshot.absolute()
    try:
        policy = load(root / "permit.json")
        if (policy["reader"] != "auditor" or policy["scope"] != "b/doc-1/count/1/0"
                or policy["read"] is not True):
            return Decision("D", "no_read")
    except (OSError, ValueError, KeyError, TypeError):
        return Decision("D", "no_read")
    try:
        ticket = load(root / "ticket.json")
        view = load(root / "view.json")
        request = ticket["request"]
        attempt = ticket["attempt"]
        spec = {"budget": 10, "timeout": 60, "concurrency": 2, "roles": {"count": "reader"}}
        route = dict(slot="doc-1", stage="count", revision=1, page=0, text=request["text"])
        if (not isinstance(request["text"], str) or not isinstance(attempt, str)
                or not re.fullmatch("[0-9a-f]{32}", attempt)
                or canonical(request) != canonical(route)
                or canonical(view["request"]) != canonical(request)):
            return Decision("S", "input")
        row, links = ledger(root)
        if (row["spec"] != canonical(spec) or row["request"] != canonical(request)
                or row["digest"] != digest(request) or row["attempt"] != attempt
                or tuple(row[k] for k in ("batch", "slot", "stage", "role", "rev",
                                          "page", "model", "reserve"))
                != ("b", "doc-1", "count", "reader", 1, 0, "fixture", 4)):
            return Decision("S", "binding")
        if row["state"] in ("running", "unknown"):
            return Decision("U", "unsettled")
        if (row["state"] != "done" or row["job_state"] != "running"
                or (row["used"], row["held"]) != (2, 0)
                or links != [("fixture", "stub", attempt)]):
            return Decision("S", "ledger")
        envelope = json.loads(row["receipt"], object_pairs_hook=unique)
        body = envelope["body"]
        if envelope["digest"] != digest(body):
            return Decision("S", "receipt")
        count = len(re.findall(r"\S+", request["text"]))
        if type(body["output"]) is not int or body["output"] != count:
            return Decision("S", "answer")
        expected = dict(model="fixture", input=digest(request), attempt=attempt,
                        output=count, cost=2, input_tokens=0, output_tokens=0)
        if canonical(body) != canonical(dict(expected, provider_id="stub",
                                              raw_digest=digest(expected))):
            return Decision("S", "receipt")
        blocked = supports(ticket, view)
        if blocked:
            return blocked
        if policy.get("effect_read") is not True:
            return Decision("U", "effect_denied")
        try:
            effect = load(root / "effect.json")
        except OSError:
            return Decision("U", "unverified_effect")
        if canonical(effect) != canonical(expected):
            return Decision("S", "effect")
        return Decision("R", "confirmed", count)
    except (OSError, sqlite3.OperationalError):
        return Decision("U", "unavailable")
    except (ValueError, KeyError, TypeError, AttributeError, sqlite3.DatabaseError):
        return Decision("S", "malformed")


def audit(read_current):
    """Discard a provisional opinion. Ask the host for a fresh pass before return."""
    with read_current() as snapshot:
        review(snapshot)
    with read_current() as snapshot:
        return review(snapshot)
