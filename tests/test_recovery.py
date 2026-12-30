"""Fresh CLI calls for the new plan, from the receiver's bytes to verification."""

import json
import unittest

from tests import test_cli


class Commands(unittest.TestCase):
    setUp = test_cli.CLITests.setUp
    run_core = test_cli.CLITests.run_core

    def put(self, n, obj):
        p = self.base / n
        p.write_text(json.dumps(obj))
        return p

    def test_recover(self):
        plan = self.run_core("example", "--sealed")
        self.assertEqual(plan["version"], 2)
        self.run_core("init", self.put("new", plan))
        (self.root / "source.txt").write_bytes(b"source")
        (self.root / "draft.txt").write_bytes(b"item")
        receiver = self.base / "incoming"
        receiver.write_bytes(b"item")
        ticket = self.run_core("resume", "draft", raw=True)
        self.run_core("submit", "draft", "--key", "s", "--ticket", ticket, "--as", "writer")
        args = ["--workspace", plan["id"], "--ticket", ticket, "--origin", "reader"]
        packets = self.put(
            "end",
            self.run_core("seal", self.put("totals", {"desk-log": 1, "archive-log": 0}), *args),
        )
        self.run_core("collect", "draft", packets, "--key", "e", "--at", 2, "--as", "reader")
        self.assertIn("第 1 条", self.run_core("recover", raw=True))
        self.run_core("review", "draft", "--key", "v1", "--at", 3, "--as", "reader", code=1)
        self.run_core("resume", "draft", code=2)
        record = self.run_core(
            "part",
            receiver,
            *args,
            "--revision",
            1,
            "--item",
            "draft",
            "--source",
            "desk-log",
            "--position",
            1,
            "--target",
            "desk",
            "--effect",
            "operation",
        )
        got = self.run_core(
            "collect",
            "draft",
            self.put("row", record),
            "--as",
            "reader",
            "--key",
            "r",
            "--at",
            4,
        )
        self.assertEqual(got["entry"]["position"], 1)
        self.assertEqual(self.run_core("recover", "--json")["summary"]["review"], ["draft"])
        self.run_core("review", "draft", "--key", "v2", "--at", 5, "--as", "reader")
        self.assertEqual(self.run_core("verify", code=1)["summary"]["reusable"], ["draft"])
        self.assertIn("全程只提交过三份", self.run_core("demo", "--sealed", raw=True))

    def test_advice_cannot_open_workspace(self):
        rows = self.put(
            "trace", [{"active": ["r", "s"], "output": False}, {"active": [], "output": True}]
        )
        candidates = self.run_core("routes", rows, "--max-lag", 1)
        self.assertEqual(
            candidates["candidates"], [{"resource": "r", "lag": 1}, {"resource": "s", "lag": 1}]
        )
        data = self.put("visits", [{"run": str(i), "steps": [["a", "y"]]} for i in range(4)])
        case = {"query": "a", "history": []}
        assumptions = {"model": {"b": {"a": ["x", "b"]}}, "starts": ["b"]}
        self.assertEqual(
            self.run_core("predict", self.put("query", {**case, **assumptions}))["outputs"],
            ["x"],
        )
        for table in [
            self.run_core("learn", data),
            self.run_core("select", data, "--split", 3, "--pad", "a", "x"),
        ]:
            model = self.put("table", table)
            sample = self.put("case", case)
            self.assertEqual(self.run_core("forecast", model, sample)["output"], "y")
            prediction = self.run_core(
                "forecast", model, sample, "--assuming", self.put("world", assumptions)
            )
            self.assertIsNone(prediction["output"])
            self.assertFalse(prediction["execution_authorized"])
            self.run_core(
                "forecast", model, sample, "--assuming", self.put("blank", None), code=2
            )
            later = self.put("later", [{"run": "late", "steps": [["a", "x"]]}])
            self.assertEqual(
                self.run_core("monitor", model, later)["stopped"]["a"]["position"], 1
            )
            self.assertEqual(
                self.run_core("forecast", model, sample, "--after", later)["reason"],
                "past_contradiction",
            )
            self.run_core("forecast", model, sample, "--after", self.put("none", None), code=2)
            self.run_core("--since", "broken", "forecast", model, sample, code=2)
        self.assertFalse(self.root.exists())
