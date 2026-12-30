"""Run the workspace on pinned public Git trees. Never execute branch files."""

import argparse
import hashlib
import io
import json
import re
import subprocess
import sys
import tarfile
from pathlib import Path
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from agent_core import Store, sha
from corework.contract import canonical, fingerprint, require
from corework.files import receipt, receipt_path
from corework.ledger import coverage
from corework.workspace import Workspace

ROOT = Path(__file__).resolve().parents[2]
BASE = "6becc9563734ec289b3ccaac77cd509162c2821b"
LINES = ("07", "08", "09", "10", "11", "E1", "E2", "E3")


def git(repo, *args):
    return subprocess.check_output(["git", "-C", str(repo), *args])


def inventory(repo, head, folder):
    require(
        re.fullmatch("[0-9a-f]{40}", head)
        and re.fullmatch("wake/[a-z0-9]+/prairie/thirteenth", folder),
        "unexpected archive scope",
    )
    raw = git(repo, "archive", "--format=tar", head + ":" + folder)
    result = {}
    with tarfile.open(fileobj=io.BytesIO(raw)) as archive:
        for entry in archive:
            if entry.isdir():
                continue
            require(entry.isfile() and entry.name not in result, "ambiguous archive")
            result[entry.name] = hashlib.sha256(archive.extractfile(entry).read()).hexdigest()
    return result


def current(root):
    view = Workspace(root).status()
    return {row["id"]: row["state"] for row in view["rows"]}


def register(root, receiver, name, payload, expected):
    # Hash the actual delivery and the archived inventory separately.
    ws = Workspace(root)
    ticket = ws.status()["tickets"][name]
    (root / (name + ".json")).write_bytes(canonical(payload))
    ack = ws.commit(
        "deposit." + name,
        {"action": "submit", "item": name, "actor": "author", "ticket": ticket},
    )
    reference = receiver / (name + ".json")
    reference.write_bytes(canonical(expected))
    evidence = receipt("eight", ticket, name, 1, "desk." + name, "audit", reference)
    path = root / receipt_path(name, 1)
    path.parent.mkdir(parents=True)
    path.write_bytes(canonical(evidence))
    checked = Workspace(root).commit(
        "verify." + name, {"action": "review", "item": name, "actor": "audit", "at": ack["seq"]}
    )
    require(checked["state"] == "verified", "published inventory mismatch")


def historical(repo, root):
    branches = json.loads(git(repo, "show", BASE + ":prairie/thirteenth/branches.json"))
    require(set(branches) == set(LINES), "not the full eight-line snapshot")
    specs = [
        {
            "id": name,
            "title": "工作区 " + name,
            "depends": [],
            "inputs": [name + ".ref"],
            "artifact": name + ".json",
            "target": "desk." + name,
        }
        for name in LINES
    ]
    specs.append(
        {
            "id": "summary",
            "title": "八线汇总",
            "inputs": [],
            "depends": list(LINES),
            "artifact": "summary.json",
            "target": "desk.summary",
        }
    )
    ws = Workspace(root)
    ws.init(
        {
            "id": "eight",
            "version": 1,
            "worker": "author",
            "receiver": "audit",
            "owner": "lead",
            "items": specs,
        }
    )
    receiver = root.parent / "review"
    receiver.mkdir()
    actual, expected = {}, {}
    counts = {}
    for name in LINES:
        meta = branches[name]
        files = inventory(repo, meta["head"], meta["dir"])
        counts[name] = len(files)
        (root / (name + ".ref")).write_text(meta["head"], encoding="ascii")
        register(root, receiver, name, files, meta["files"])
        actual[name], expected[name] = fingerprint(files), fingerprint(meta["files"])
    require(sum(counts.values()) == 353, "unexpected public file count")
    register(root, receiver, "summary", actual, expected)
    baseline = current(root)
    require(set(baseline.values()) == {"verified"}, "partial baseline")
    outcome = {"files": counts, "initial": baseline}
    previous = branches["08"]["commits"][-2]
    prior = inventory(repo, previous, branches["08"]["dir"])
    require(len(prior) == 38 and "REPORT.md" not in prior, "unexpected pre-release version")
    (root / "08.ref").write_text(previous, encoding="ascii")
    changed = current(root)
    require(changed == {**baseline, "08": "stale", "summary": "stale"}, "lost unrelated work")
    outcome["previous_08_files"] = len(prior)
    outcome["version_changed"] = changed
    outcome["impact"] = ws.impact(["08"])
    require(outcome["impact"]["affected"] == ["08", "summary"], "wrong impact")
    (root / "08.ref").write_text(branches["08"]["head"], encoding="ascii")
    require(current(root) == baseline, "file snapshot failed to return to baseline")
    (root / "07.json").unlink()
    (root / receipt_path("09", 1)).unlink()
    for name in ("E1", "E2", "E3"):
        path = root / receipt_path(name, 1)
        facts = json.loads(path.read_bytes())
        if name == "E1":
            facts["records"][0]["target"] = "desk.E2"
        elif name == "E2":
            facts["records"].append(dict(facts["records"][0]))
        else:
            facts["records"][0]["revision"] = 2
        path.write_bytes(canonical(facts))
    injected = current(root)
    require(
        injected
        == {
            **baseline,
            "07": "stale",
            "09": "unknown",
            "E1": "conflict",
            "E2": "conflict",
            "E3": "conflict",
            "summary": "stale",
        },
        "missed a negative control",
    )
    outcome["faults"] = injected
    outcome["groups"] = ws.status()["summary"]
    require(
        outcome["groups"]["next"] == ["07"]
        and outcome["groups"]["reusable"] == ["08", "10", "11"],
        "unsafe resume recommendation",
    )
    return outcome


def old_store(root):
    store = Store(root)
    batch = "planned"
    spec = {"roles": {"read": "reader"}, "budget": 100, "timeout": 600, "concurrency": 1}
    store.create(batch, spec)
    store.change(batch, "start")
    names = [f"page{n:03}" for n in range(100)]
    for name in names[:97]:
        req = {"slot": name, "stage": "read", "revision": 1, "page": 0}
        attempt, _ = store.claim(batch, spec, req, "local", 1)
        store.settle(
            batch,
            attempt,
            {
                "attempt": attempt,
                "input": sha(req),
                "model": "local",
                "cost": 1,
                "input_tokens": 0,
                "output_tokens": 0,
                "output": name,
            },
        )
    store.change(batch, "finish")
    result = coverage(store.path, names, batch, "read")
    require(
        not store.pending(batch)
        and result["batch_state"] == "finished"
        and result["settled"] == names[:97]
        and result["missing"] == names[97:]
        and not result["execution_covered"],
        "false completion",
    )
    return {
        "planned": len(names),
        "settled": len(result["settled"]),
        "pending": 0,
        "missing": result["missing"],
        "batch_state": result["batch_state"],
        "execution_covered": result["execution_covered"],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=ROOT)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    with TemporaryDirectory() as tmp:
        actual = {
            "public_archive": historical(args.repo, Path(tmp) / "workspace"),
            "synthetic_store": old_store(Path(tmp) / "ledger"),
        }
    text = json.dumps(actual, indent=2) + "\n"
    if args.check:
        require(
            Path(__file__).with_name("pilot.json").read_text(encoding="utf-8") == text,
            "pilot drift",
        )
        print("8 lines, 353 public files, 1 summary and 100 planned slots verified")
    else:
        print(text, end="")


if __name__ == "__main__":
    main()
