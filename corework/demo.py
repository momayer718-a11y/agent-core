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
