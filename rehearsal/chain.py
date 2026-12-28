"""Replay observed actions on fresh boards and reconcile real timed-out Core work."""

import json
import time
from contextlib import ExitStack
from pathlib import Path
from tempfile import TemporaryDirectory

from agent_core import Store, sha

from . import board, fault, intake
from .operator_host import SITES
from .session import BULLETIN, OLD, exact, open_session
from .world import PROOF

PILOT = Path(__file__).with_name("pilot.json")
SPEC = {"budget": 20, "concurrency": 5, "timeout": 1, "roles": {"publish": "editor"}}


def request(name):
    return {
        "slot": name,
        "revision": BULLETIN["revision"],
        "stage": "publish",
        "page": 0,
        "packet": dict(BULLETIN),
    }


def verify(folder, expected, delivery):
    """Trusted local cross-check. Match a real file to the only row of this revision."""
    inspected = board.inspect(folder, expected["slot"])
    if inspected.get("busy"):
        return None
    rows = [row for row in inspected["rows"] if row["revision"] == expected["revision"]]
    if len(rows) != 1 or not exact(rows[0], expected):
        return None
    if delivery.is_symlink() or not delivery.is_dir():
        return None
    files = [p for p in delivery.iterdir() if p.name.lower().endswith(".txt")]
    if len(files) != 1 or files[0].is_symlink() or not files[0].is_file():
        return None
    if files[0].name != str(rows[0]["serial"]) + ".txt":
        return None
    if files[0].read_bytes() != expected["body"].encode("utf-8"):
        return None
    return {"entry": rows[0], "body_hash": sha(expected["body"])}


def receipt(name, attempt, proof):
    if proof is None:
        raise ValueError("missing delivery evidence")
    return {
        "attempt": attempt,
        "input": sha(request(name)),
        "model": "local",
        "cost": 1,
        "input_tokens": 0,
        "output_tokens": 0,
        "output": {"site": name, **proof},
    }


def summary(store):
    row = store.get("edition")
    return {
        "state": row["state"],
        "held": row["held"],
        "used": row["used"],
        "pending": sorted(r["slot"] for r in store.pending("edition")),
    }


def move_edition(sites, base, *, stale):
    for name, s in sites.items():
        if stale:
            fault.print_once(s.path, OLD, base / name)
        else:
            (base / name).mkdir()
            for p in (s.path / "edition").glob("*.txt"):
                (base / name / p.name).hardlink_to(p)


def accepted(sites, base):
    # These private directories are quiescent while the receiver examines them.
    if set(sites) != set(intake.STATIONS) or intake.intake(base)["state"] != "ready":
        return {}
    answers = {}
    distinct = set()
    for name, site in sites.items():
        found = verify(site.path, BULLETIN, base / name)
        if found is None:
            continue
        label = str(found["entry"]["serial"]) + ".txt"
        target = base / name / label
        source = site.path / "edition" / label
        if source.is_symlink() or not source.is_file() or not target.samefile(source):
            continue
        status = target.stat()
        identity = status.st_dev, status.st_ino
        if identity in distinct:
            return {}
        distinct.add(identity)
        answers[name] = found
    return answers


def experiment(root):
    evidence = json.loads(PILOT.read_text(encoding="utf-8"))
    if sorted(r["id"] for r in evidence) != sorted(SITES):
        raise ValueError("incomplete exchange")
    folder = root / "ledger"
    store = Store(folder)
    store.create("edition", SPEC)
    store.change("edition", "start")
    attempts = {}
    sites = {}
    with ExitStack() as stack:
        for name, (schedule, access) in SITES.items():
            attempt, _ = store.claim("edition", SPEC, request(name), "local", 4)
            if not attempt:
                raise AssertionError("no attempt")
            attempts[name] = attempt
            sites[name] = stack.enter_context(
                open_session(root / name, schedule, access)
            )

        deadline = max(r["deadline"] for r in store.pending("edition"))
        time.sleep(max(0, deadline - time.time()) + 0.01)
        store = Store(folder)
        if store.sweep("edition") != len(sites) or any(
            row["state"] != "unknown" for row in store.pending("edition")
        ):
            raise AssertionError("expected actual timeouts")
        initial = summary(store)

        for record in evidence:
            site = sites[record["id"]]
            for action, _ in record["log"]:
                site.request(action)
            if [list(pair) for pair in site.log] != record[
                "log"
            ] or site.finish() != record["effect"]:
                raise AssertionError("operator trial did not reproduce")

        current = root / "current"
        stale = root / "stale"
        current.mkdir()
        stale.mkdir()
        move_edition(sites, current, stale=False)
        move_edition(sites, stale, stale=True)
        old = intake.intake(stale)
        new = intake.intake(current)
        old_proof = accepted(sites, stale)
        fresh = accepted(sites, current)
        if old_proof or set(fresh) != set(sites):
            raise AssertionError("version gate")
        # First clear only claims with a matching confirmation by the operator.
        for record in evidence:
            if record["decision"] == "done":
                if not any(value in PROOF for _, value in record["log"]):
                    raise AssertionError("unsupported decision")
                name = record["id"]
                store.settle(
                    "edition",
                    attempts[name],
                    receipt(name, attempts[name], fresh[name]),
                    reconcile=True,
                )
        after_confirmed = summary(store)

        # Re-open the ledger. Independent print and row evidence now exist even
        # for an entry not visible to the first operator. No second submission.
        store = Store(folder)
        for row in store.pending("edition"):
            name = row["slot"]
            if row["digest"] != sha(request(name)):
                raise AssertionError("stale request")
            proof = accepted(sites, current).get(name)
            store.settle(
                "edition",
                row["attempt"],
                receipt(name, row["attempt"], proof),
                reconcile=True,
            )
        store.change("edition", "resume")
        for name in sites:
            attempt, found = store.claim("edition", SPEC, request(name), "local", 4)
            if attempt is not None or found != dict(site=name, **fresh[name]):
                raise AssertionError("re-dispatch on replay")
        store.change("edition", "finish")
        return {
            "before": initial,
            "after_confirmed": after_confirmed,
            "final": summary(store),
            "stale": {"read": old, "bound": len(old_proof)},
            "current": {"read": new, "bound": len(fresh)},
            "reused": len(sites),
        }


def study():
    with TemporaryDirectory() as tmp:
        return experiment(Path(tmp))


if __name__ == "__main__":
    print(json.dumps(study(), indent=2, sort_keys=True))
