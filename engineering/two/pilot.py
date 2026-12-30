"""Local acceptance on published branch files and independent product bytes.

Only Git objects are read. No branch program is run. The trusted CLI and
its package are copied into a clean reader process. All faults occur in
throwaway workspaces. An exit inside collect is deliberate.
"""

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from corework.contract import canonical, fingerprint, require
from corework.evidence import directory, part, seal
from corework.workspace import Workspace

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
LABELS = {
    "07": "最上游的待核项",
    "08": "同一份证据的恢复",
    "09": "缺失范围",
    "10": "延迟候选",
    "11": "中文接手说明",
    "E1": "本机分段存放",
    "E2": "重复效果核对",
    "E3": "漏记后的可能状态",
}
END = "integration"
TOTALS = {"archive": 1, "inspection": 2}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def git_file(repo, commit, path):
    require(
        re.fullmatch("[a-f0-9]{40}", commit)
        and re.fullmatch("[A-Za-z0-9_./-]+", path)
        and ".." not in path,
        "bad Git source",
    )
    return subprocess.check_output(["git", "-C", str(repo), "show", commit + ":" + path])


def sources(repo, manifest):
    """Compare project areas with the receiver's separately addressed product."""
    require(manifest["lines"].keys() == LABELS.keys(), "wrong area inventory")
    made, received, refs, modules = {}, {}, {}, {}
    for name in LABELS:
        item = manifest["lines"][name]
        refs[name] = item["head"]
        modules[name] = item["module"]
        path = modules[name] + ".py"
        made[name] = git_file(repo, refs[name], item["folder"] + "/" + path)
        received[name] = git_file(repo, manifest["product"], "corework/" + path)
        require(
            sha(made[name]) == item["files"][path] and made[name] == received[name],
            "branch and product differ",
        )
    made[END] = canonical({k: sha(v) for k, v in made.items()})
    received[END] = canonical({k: sha(v) for k, v in received.items()})
    refs[END] = manifest["product"]
    modules[END] = "inventory"
    return made, received, refs, modules


def plan(modules):
    items = []
    for name, title in {**LABELS, END: "八项集成清单"}.items():
        items.append(
            dict(
                id=name,
                title=title,
                inputs=[name + ".ref"],
                depends=list(LABELS) if name == END else [],
                artifact=name + ".bin",
                target="corework." + modules[name],
                sources=list(TOTALS),
            )
        )
    return dict(
        version=2,
        id="acceptance2",
        worker="author",
        receiver="reader",
        owner="lead",
        items=items,
    )


def commit(root, op, name, **args):
    ws = Workspace(root)
    seq = ws.replay()["at"]
    actor = {"collect": "reader", "review": "reader", "submit": "author"}.get(op, "lead")
    if op != "submit":
        args["at"] = seq
    if actor == "lead":
        args["reason"] = "rehearsal"
    return ws.commit(f"op.{seq}", dict(action=op, item=name, actor=actor, **args))


def feed(inbox, ack, target):
    """The two sources and common operation ID are synthetic receiver facts."""
    name = ack["item"]
    base = ("acceptance2", ack["ticket"], "reader")
    return [seal(*base, dict(TOTALS))] + [
        part(
            *base,
            name,
            ack["revision"],
            target,
            s,
            i,
            f"received-{name}-{ack['revision']}",
            inbox / (name + ".bin"),
        )
        for s, i in [("archive", 1), ("inspection", 1), ("inspection", 2)]
    ]


def operation(root, packet):
    at = Workspace(root).replay()["at"]
    return [f"op.{at}", dict(action="collect", actor="reader", item="08", packet=packet, at=at)]


def child(host, root, mode, payload):
    # Pass neither old chat nor plans, the Git repository or simulation generator.
    code = """import json,os,sys
sys.path.insert(0, '.')
from corework import journal
from corework.workspace import Workspace
from corework.cli import main
root,mode=sys.argv[1:]
data=json.load(sys.stdin)
if mode=='read':
    raise SystemExit(main(['--root',root,'--since',data,'recover','--json']))
if mode=='advice':
    raise SystemExit(main(data))
if mode=='orphan':
    journal.append=lambda *a:os._exit(71)
Workspace(root).commit(*data)
os._exit(72)
"""
    result = subprocess.run(
        [sys.executable, "-I", "-B", "-c", code, str(root), mode],
        input=canonical(payload),
        cwd=host,
        timeout=180,
        capture_output=True,
        env={"PATH": os.defpath, "HOME": str(host), "LC_CTYPE": "en_US.UTF-8"},
    )
    code = {"orphan": 71, "lost_ack": 72}.get(mode, 0)
    require(result.returncode == code and not result.stderr, "unexpected child exit")
    return json.loads(result.stdout) if not code else code


def build(root, inbox, inputs, host=None):
    made, received, refs, modules = inputs
    ws = Workspace(root)
    frozen = plan(modules)
    ws.init(frozen)
    inbox.mkdir()
    saved = {}
    for row in frozen["items"]:
        k = row["id"]
        (root / (k + ".ref")).write_bytes(refs[k].encode())
        (root / row["artifact"]).write_bytes(made[k])
        (inbox / (k + ".bin")).write_bytes(received[k])
        ack = commit(root, "submit", k, ticket=ws.status()["tickets"][k])
        packets = feed(inbox, ack, row["target"])
        saved[k] = packets
        for p in packets if host is not None else reversed(packets):
            if k == "08" and p == packets[-1] and host is not None:
                cmd = operation(root, p)
                before = ws.status()
                require(child(host, root, "orphan", cmd) == 71, "missing early exit")
                require(path(root, k, p).read_bytes() == canonical(p), "no orphan created")
                after = child(host, root, "read", before["checkpoint"])
                require(
                    after["seq"] == before["seq"]
                    and after["observations"]["08"]["missing"] == {"inspection": [[2, 2]]},
                    "unindexed data changed coverage",
                )
                require(child(host, root, "lost_ack", cmd) == 72, "missing late exit")
                ack2 = ws.commit(*cmd)
                require(
                    ack2["replayed"] and ack2["seq"] == before["seq"] + 1 == ws.replay()["at"],
                    "duplicate observation",
                )
            else:
                commit(root, "collect", k, packet=p)
        require(commit(root, "review", k)["state"] == "verified", "incomplete receipt")
    require(ws.status()["summary"]["complete"], "initial handoff")
    return saved


def path(root, name, packet):
    return root / directory(name, 1) / (fingerprint(packet) + ".json")


def cold_projection(root):
    v = Workspace(root).status()
    return {
        k: v[k] for k in ("summary", "rows", "submitted_tickets", "revisions", "observations")
    }


def state(root, name):
    return Workspace(root).show(name)["state"]


def fault_copy(root, sibling):
    return shutil.copytree(root, root.parent / sibling)


def mutations(root, packets):
    result = {}
    for field, value in [
        ("target", "wrong"),
        ("revision", 2),
        ("effect", "second-id"),
        ("digest", "0" * 64),
    ]:
        w = fault_copy(root, field)
        p = packets["E2"][1]
        extra = {**p, "record": {**p["record"], field: value}}
        commit(w, "collect", "E2", packet=extra)
        verdict = commit(w, "review", "E2")["state"]
        path(w, "E2", extra).unlink()
        status = Workspace(w).status()
        require(
            verdict == state(w, "E2") == "conflict"
            and "E2" not in status["tickets"]
            and len(status["summary"]["reusable"]) == 7
            and END in status["summary"]["hold"],
            field,
        )
        result[field] = verdict
    w = fault_copy(root, "shared-effect")
    p = packets["08"][1]
    shared = {**p, "record": {**p["record"], "effect": packets["07"][1]["record"]["effect"]}}
    commit(w, "collect", "08", packet=shared)
    overlap = Workspace(w).recover()
    require(
        state(w, "08") == state(w, "07") == "conflict"
        and len(overlap["summary"]["reusable"]) == 6
        and overlap["rows"][-1]["roots"] == ["07", "08"],
        "one effect claimed by two tickets",
    )
    result["shared_effect_roots"] = overlap["rows"][-1]["roots"]
    w = fault_copy(root, "rights")
    commit(w, "revoke", "E1", permission="review")
    require(state(w, "E1") == "blocked", "revoked access")
    try:
        commit(w, "collect", "E1", packet=packets["E1"][1])
    except ValueError:
        pass
    else:
        raise AssertionError("collected with revoked authority")
    commit(w, "grant", "E1", permission="review")
    require(state(w, "E1") == "submitted", "new receiver must review")
    commit(w, "review", "E1")
    require(state(w, END) == "stale", "authorization change incorrectly reused")
    result["new_receiver_epoch"] = state(w, END)
    w = fault_copy(root, "new-source")
    (w / "10.ref").write_bytes(b"new edition")
    require(Workspace(w).status()["summary"]["next"] == ["10"], "scope of changed work")
    ack = commit(w, "submit", "10", ticket=Workspace(w).status()["tickets"]["10"])
    require(ack["revision"] == 2, "no new revision")
    try:
        commit(w, "collect", "10", packet=packets["10"][1])
    except ValueError:
        pass
    else:
        raise AssertionError("old ticket admitted")
    require(state(w, "10") == "unknown", "new revision inherited approval")
    result["old_ticket"] = "rejected"
    return result


def learner_during_loss(host, root, expected):
    samples = [{"run": "r" + str(i), "steps": [["a", "y"], ["b", "y"]]} for i in range(3)]
    (host / "observed").write_bytes(canonical(samples))
    model = child(host, root, "advice", ["--root", str(root), "learn", "observed"])
    (host / "table").write_bytes(canonical(model))
    (host / "case").write_bytes(canonical({"history": [["a", "y"], ["a", "y"]], "query": "a"}))
    answer = child(host, root, "advice", ["--root", str(root), "forecast", "table", "case"])
    require(answer["output"] == "y" and not answer["execution_authorized"], "advice boundary")
    require(Workspace(root).recover() == expected, "prediction changed work state")
    return {"advice": answer["output"], "access_granted": False, "recovery_unchanged": True}


def run(d, inputs):
    root = d / "work"
    host = d / "clean"
    host.mkdir()
    shutil.copyfile(ROOT / "agent_core.py", host / "agent_core.py")
    shutil.copytree(
        ROOT / "corework",
        host / "corework",
        ignore=shutil.ignore_patterns("__pycache__", "*.pyc"),
    )
    packets = build(root, d / "inbox", inputs, host)
    cold = d / "cold"
    build(cold, d / "fresh-inbox", inputs)
    ws = Workspace(root)
    before = ws.status()
    baseline = cold_projection(cold)
    require(cold_projection(root) == baseline, "cold start differs")
    require(
        before["checkpoint"] != Workspace(cold).status()["checkpoint"],
        "ordering test did not differ",
    )
    faults = mutations(root, packets)
    page = packets["08"][-1]
    path(root, "08", page).unlink()
    require(commit(root, "review", "08")["state"] == "unknown", "missed missing row")
    handoff = child(host, root, "read", before["checkpoint"])
    rows = {row["id"]: row for row in handoff["rows"]}
    require(
        rows["08"]["missing"] == {"inspection": [[2, 2]]} and rows[END]["roots"] == ["08"],
        "wrong diagnosis",
    )
    require(
        len(handoff["summary"]["reusable"]) == 7 and not ws.status()["tickets"],
        "unsafe action available",
    )
    learning = learner_during_loss(host, root, handoff)
    separate = fault_copy(root, "unrelated")
    commit(separate, "invalidate", "11")
    require(
        Workspace(separate).status()["summary"]["next"] == ["11"], "independent task blocked"
    )
    ticket = Workspace(separate).status()["tickets"]["11"]
    new = commit(separate, "submit", "11", ticket=ticket)
    for p in feed(d / "inbox", new, "corework." + inputs[3]["11"]):
        commit(separate, "collect", "11", packet=p)
    commit(separate, "review", "11")
    require(
        state(separate, "11") == "verified" and state(separate, "08") == "unknown",
        "independent work",
    )
    commit(root, "collect", "08", packet=page)
    require(
        state(root, "08") == "submitted" and not ws.status()["summary"]["complete"],
        "approval too early",
    )
    commit(root, "review", "08")
    ready = child(host, root, "read", before["checkpoint"])
    require(
        ready["summary"]["complete"] and cold_projection(root) == baseline,
        "repair changed work",
    )
    submissions = sum(e["action"] == "submit" for e in ws.replay()["events"])
    require(submissions == 9, "unexpected resubmission")
    return {
        "source_sha256": {k: sha(blob) for k, blob in inputs[0].items()},
        "rows_per_delivery": TOTALS,
        "child_exit_codes": [71, 72],
        "unindexed_block_accepted": False,
        "lost_ack_replayed": True,
        "loss": {
            "missing": rows["08"]["missing"],
            "integration_roots": rows[END]["roots"],
            "reusable": handoff["summary"]["reusable"],
            "independent_revision_in_copy": new["revision"],
        },
        "recovery": {
            "new_submissions": 0,
            "total_submissions": submissions,
            "reused": ready["summary"]["reusable"],
            "same_as_reverse_order_cold_start": True,
        },
        "while_missing": learning,
        "faults_in_separate_copies": faults,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=ROOT)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    manifest = json.loads((HERE / "inventory.json").read_bytes())
    with TemporaryDirectory() as d:
        result = run(Path(d), sources(args.repo, manifest))
    text = json.dumps(result, indent=2) + "\n"
    if args.check:
        require((HERE / "pilot.json").read_text(encoding="utf-8") == text, "pilot drift")
        print("8 areas, 9 approvals, 2 process exits, 1 repaired receipt and 0 resubmissions")
    else:
        print(text, end="")


if __name__ == "__main__":
    main()
