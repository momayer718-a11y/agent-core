"""Entirely local rehearsal. The two folders simulate different parties."""

from pathlib import Path
from tempfile import TemporaryDirectory

from .contract import canonical
from .files import receipt, receipt_path
from .workspace import Workspace


def example():
    return {
        "version": 1,
        "id": "edition1",
        "owner": "lead",
        "worker": "writer",
        "receiver": "reader",
        "items": [
            {
                "id": "draft",
                "title": "整理原始记录",
                "depends": [],
                "inputs": ["source.txt"],
                "artifact": "draft.txt",
                "target": "desk",
            },
            {
                "id": "chart",
                "title": "核对图表",
                "depends": [],
                "inputs": [],
                "artifact": "chart.txt",
                "target": "desk",
            },
            {
                "id": "report",
                "title": "合并报告",
                "depends": ["draft", "chart"],
                "inputs": [],
                "artifact": "report.txt",
                "target": "archive",
            },
        ],
    }


def demo():
    def view():
        snapshot = Workspace(root).status()
        return {row["id"]: row["state"] for row in snapshot["rows"]}

    with TemporaryDirectory() as tmp:
        root = Path(tmp) / "work"
        inbox = Path(tmp) / "receiver"
        inbox.mkdir()
        plan = example()
        Workspace(root).init(plan)
        (root / "source.txt").write_bytes(b"edition 1")
        stages = {"计划已登记": view()}
        for spec in plan["items"]:
            name = spec["id"]
            ticket = Workspace(root).status()["tickets"][name]
            artifact = root / spec["artifact"]
            artifact.write_text(f"sample for {name}", encoding="utf-8")
            ack = Workspace(root).commit(
                "make-" + name,
                {"action": "submit", "item": name, "actor": "writer", "ticket": ticket},
            )
            if name == "draft":
                stages["交班前，第一份产物尚待接收方核对"] = view()
            delivered = inbox / spec["artifact"]
            delivered.write_bytes(artifact.read_bytes())
            facts = receipt("edition1", ticket, name, 1, spec["target"], "reader", delivered)
            path = root / receipt_path(name, 1)
            path.parent.mkdir(parents=True)
            path.write_bytes(canonical(facts))
            Workspace(root).commit(
                "see-" + name,
                {"action": "review", "item": name, "actor": "reader", "at": ack["seq"]},
            )
        stages["接收方核对三份产物"] = view()
        (root / "source.txt").write_bytes(b"edition 2")
        stages["只修改原始记录，图表仍可用"] = view()
        (root / receipt_path("chart", 1)).unlink()
        stages["图表回执丢失，禁止重发"] = view()
        return stages


def segmented():
    """Opt-in manifests, keeping legacy plans and demonstrations intact."""
    plan = example()
    plan.update(id="edition2", version=2)
    for row in plan["items"]:
        row["sources"] = ["desk-log", "archive-log"]
    return plan


def rehearsal():
    """Three items, an independent receiver, loss and exact repair in a disposable copy."""
    from .briefing import render_recovery
    from .evidence import part, seal, directory
    from .contract import fingerprint

    with TemporaryDirectory() as tmp:
        root = Path(tmp) / "work"
        inbox = Path(tmp) / "inbox"
        inbox.mkdir()
        plan = segmented()
        Workspace(root).init(plan)
        (root / "source.txt").write_bytes(b"source")
        view = []

        def record(title):
            status = Workspace(root).recover()
            view.append(title + "\n" + render_recovery(status["rows"]))

        def receive(name, packet=None):
            at = Workspace(root).replay()["at"]
            cmd = {
                "item": name,
                "actor": "reader",
                "at": at,
                "action": "review" if packet is None else "collect",
            }
            if packet is not None:
                cmd["packet"] = packet
            return Workspace(root).commit(f"receipt-{at}", cmd)

        for spec in plan["items"]:
            name = spec["id"]
            ticket = Workspace(root).status()["tickets"][name]
            path = root / spec["artifact"]
            path.write_bytes(name.encode())
            Workspace(root).commit(
                "make-" + name,
                {"action": "submit", "actor": "writer", "item": name, "ticket": ticket},
            )
            dest = inbox / path.name
            dest.write_bytes(path.read_bytes())
            base = (plan["id"], ticket, "reader")
            receive(name, seal(*base, {"desk-log": 2, "archive-log": 1}))
            for source, i in [("desk-log", 1), ("archive-log", 1), ("desk-log", 2)]:
                packet = part(*base, name, 1, spec["target"], source, i, "effect-" + name, dest)
                if name == "draft" and i == 2:
                    backup = packet
                    record("一　第一份收件记录缺一条，图表可以继续")
                receive(name, packet)
            receive(name)
        (root / directory("draft", 1) / (fingerprint(backup) + ".json")).unlink()
        receive("draft")
        record("二　合并后再次失去同一条记录，图表仍可复用")
        receive("draft", backup)
        record("三　只补回证据，原版本仍等接收方复核")
        receive("draft")
        record("四　原交付核对一致，合并结果恢复，全程只提交过三份产物")
        return "\n\n".join(view)
