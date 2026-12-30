"""Each command runs in a new interpreter with a separate temporary root."""

import json
import os
import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from corework.demo import example


class CLITests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        self.root = self.base / "work"
        self.plan = self.base / "edition.json"
        self.plan.write_text(json.dumps(example()), encoding="utf-8")

    def run_core(self, *args, code=0, raw=False):
        result = subprocess.run(
            [sys.executable, "-B", "-m", "corework", "--root", str(self.root), *map(str, args)],
            check=False,
            capture_output=True,
            text=True,
            timeout=30,
            cwd=Path(__file__).resolve().parents[1],
            env={"PATH": os.defpath, "HOME": str(self.base), "LC_CTYPE": "en_US.UTF-8"},
        )
        self.assertEqual(result.returncode, code, (args, result.stderr, result.stdout))
        self.assertNotIn("Traceback", result.stderr)
        if code == 2:
            self.assertEqual(result.stdout, "")
            return result.stderr
        self.assertEqual(result.stderr, "")
        return result.stdout.strip() if raw else json.loads(result.stdout)

    def test_three_distinct_roles_with_restarted_hosts(self):
        self.run_core("init", self.plan)
        (self.root / "source.txt").write_bytes(b"source")
        text = self.run_core("handoff", raw=True)
        self.assertIn("整理原始记录", text)
        self.assertIn("report", text)
        self.assertEqual(self.run_core("show", "draft")["item"]["inputs"], ["source.txt"])
        checkpoint = self.run_core("status")["checkpoint"]
        self.assertEqual(
            self.run_core("--since", checkpoint, "status")["checkpoint"], checkpoint
        )
        self.run_core("--since", "100." + "0" * 64, "resume", code=2)
        self.assertEqual(self.run_core("resume")["summary"]["next"], ["draft", "chart"])
        self.run_core("resume", "report", code=2)
        self.run_core("verify", code=1)
        for row in example()["items"]:
            name = row["id"]
            ticket = self.run_core("resume", name, raw=True)
            self.assertEqual(len(ticket), 64)
            artifact = self.root / row["artifact"]
            artifact.write_text(f"data for {name}", encoding="utf-8")
            ack = self.run_core(
                "submit", name, "--as", "writer", "--key", "s." + name, "--ticket", ticket
            )
            self.assertEqual(ack["ticket"], ticket)
            self.assertEqual(ack["revision"], 1)
            self.assertIn(name, self.run_core("status")["summary"]["review"])
            file = self.base / "independent"
            file.write_bytes(artifact.read_bytes())
            observation = self.run_core(
                "receipt",
                file,
                "--item",
                name,
                "--revision",
                1,
                "--origin",
                "reader",
                "--target",
                row["target"],
                "--workspace",
                "edition1",
                "--ticket",
                ticket,
            )
            path = self.root / "receipts" / name / "1.json"
            path.parent.mkdir(parents=True)
            path.write_text(json.dumps(observation), encoding="utf-8")
            review = self.run_core(
                "review", name, "--at", ack["seq"], "--key", "r." + name, "--as", "reader"
            )
            self.assertEqual(review["state"], "verified")
        self.assertTrue(self.run_core("verify")["summary"]["complete"])
        self.assertEqual(self.run_core("replay", "--at", 3)["at"], 3)
        self.assertEqual(self.run_core("impact", "draft")["affected"], ["draft", "report"])
        self.assertTrue(self.run_core("explain", "draft")["advisory"])
        self.run_core(
            "invalidate", "chart", "--at", 7, "--key", "i", "--as", "lead", "--reason", "重检"
        )
        self.assertEqual(self.run_core("verify", code=1)["summary"]["next"], ["chart"])
        self.run_core(
            "revoke",
            "chart",
            "submit",
            "--at",
            8,
            "--key",
            "off",
            "--as",
            "lead",
            "--reason",
            "暂停",
        )
        self.assertEqual(self.run_core("handoff", "--json")["summary"]["next"], [])
        self.run_core(
            "grant",
            "chart",
            "submit",
            "--at",
            9,
            "--key",
            "on",
            "--as",
            "lead",
            "--reason",
            "恢复",
        )
        self.assertEqual(self.run_core("resume")["summary"]["next"], ["chart"])

    def test_ambiguous_review_exit_and_no_resend(self):
        self.run_core("init", self.plan)
        ticket = self.run_core("resume", "chart", raw=True)
        (self.root / "chart.txt").write_bytes(b"chart")
        self.run_core("submit", "chart", "--ticket", ticket, "--key", "one", "--as", "writer")
        ack = self.run_core(
            "review", "chart", "--as", "reader", "--key", "two", "--at", 2, code=1
        )
        self.assertEqual(ack["state"], "unknown")
        self.run_core(
            "submit", "chart", "--ticket", ticket, "--key", "three", "--as", "writer", code=2
        )
        self.assertIn("禁止重试", self.run_core("handoff", raw=True))

    def test_invalid_inputs_leave_no_artifacts(self):
        self.run_core("status", code=2)
        self.assertFalse(self.root.exists())
        for raw in (b'{"version":1,"version":1}', b"{}", b"[]", b'{"version":0.1}', b"\xff"):
            self.plan.write_bytes(raw)
            self.run_core("init", self.plan, code=2)
            self.assertFalse(self.root.exists())
        self.run_core("init", self.base / "bad", code=2)

    def test_read_only_tools_need_no_workspace(self):
        self.assertEqual(self.run_core("example"), example())
        self.assertIn("unknown", self.run_core("demo")["图表回执丢失，禁止重发"].values())
        self.plan.write_text(
            json.dumps(
                [
                    {
                        "id": "v1",
                        "capability": "view",
                        "requires": [],
                        "active": True,
                        "tested": True,
                    }
                ]
            )
        )
        self.assertEqual(self.run_core("discover", self.plan, "view")["candidates"], ["v1"])
        self.plan.write_text(json.dumps([{"run": "a", "reads": ["q"], "changed": ["p"]}]))
        self.assertEqual(
            self.run_core("suggest", self.plan)["associations"][0]["resource"], "q"
        )
        self.plan.write_text(
            json.dumps(
                [
                    {"run": "a", "inputs": {"q": "1"}, "output": "0"},
                    {"run": "b", "inputs": {"q": "0"}, "output": "1"},
                ]
            )
        )
        self.assertEqual(
            self.run_core("compare", self.plan)["observed"]["pairs"], {"q": ["a", "b"]}
        )
        self.assertFalse(self.root.exists())

    def test_empty_execution_batch_is_not_delivery(self):
        from agent_core import Store

        self.run_core("init", self.plan)
        db = Store(self.root)
        db.create(
            "trial", {"budget": 1, "concurrency": 1, "timeout": 3, "roles": {"read": "test"}}
        )
        db.change("trial", "start")
        db.change("trial", "finish")
        report = self.run_core("ledger", "trial", "read", code=1)
        self.assertEqual(report["missing"], ["draft", "chart", "report"])
        self.assertFalse(report["execution_covered"])
        self.assertFalse(self.run_core("verify", code=1)["summary"]["complete"])

    def test_delay_keeps_both_candidates(self):
        self.plan.write_text(
            json.dumps(
                [
                    {"run": "t1", "reads": ["A"], "changed": []},
                    {"run": "t2", "reads": ["B"], "changed": ["p"]},
                    {"run": "t3", "reads": [], "changed": []},
                ]
            )
        )
        result = self.run_core("suggest", self.plan, "--previous")
        self.assertEqual(
            result["indistinguishable"],
            [[{"lag": 0, "resource": "B"}, {"lag": 1, "resource": "A"}]],
        )
        self.assertFalse(self.root.exists())
