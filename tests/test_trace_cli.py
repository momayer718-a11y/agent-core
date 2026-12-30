import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from corework.cli import main
from tests.test_trace import closed, event


class TraceCLI(unittest.TestCase):
    def setUp(self):
        root = tempfile.TemporaryDirectory()
        self.addCleanup(root.cleanup)
        self.base = Path(root.name)
        self.session = self.base / "book"

    def call(self, *args, fail=False, text=False):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = main(list(map(str, args)))
        if fail:
            self.assertEqual(code, 2)
            self.assertTrue(err.getvalue().startswith("core:"))
            self.assertFalse(out.getvalue())
            self.assertNotIn("Traceback", err.getvalue())
            return
        self.assertEqual(code, 0, err.getvalue())
        self.assertFalse(err.getvalue())
        return out.getvalue() if text else json.loads(out.getvalue())

    def save(self, key, value):
        name = self.base / key
        name.write_text(json.dumps(value), encoding="utf-8")
        return name

    def test_demo(self):
        output = self.call("trace-demo", text=True)
        self.assertIn("不能证明因果", output)
        result = self.call("trace-demo", "--json")
        self.assertFalse(result["execution_authorized"])
        self.assertEqual(result["timeline"]["candidate_history"]["lost"], 9)
        self.assertEqual(result["timeline"]["first_complete_singleton"], 6)

    def test_case_and_book_are_separate_from_work(self):
        data = closed(
            2,
            event("take", "q", 1),
            event("release", "r", 2, "A"),
            windows={"A": [1, 1], "B": [1, 1]},
        )
        path = self.save("case", data)
        rule = self.save("rule", {"windows": data["windows"]})
        batch = self.save("batch", data["events"])
        args = ["trace", path, "--before", 3, "--focus", "q"]
        one = self.call(*args)
        self.assertIn("给定条件下唯一", self.call(*args, "--text", text=True))
        start = self.call("open-trace", self.session, rule)
        self.assertIn("尚无已登记", self.call("audit-trace", self.session, "--text", text=True))
        add = ["extend-trace", self.session, batch, "--before", 3, "--at", start["checkpoint"]]
        cut = self.call(*add)
        self.assertFalse(cut["replayed"])
        self.assertTrue(self.call(*add)["replayed"])
        audit = [
            "audit-trace",
            self.session,
            "--cut",
            3,
            "--check",
            cut["checkpoint"],
            "--focus",
            "q",
        ]
        self.assertEqual(self.call(*audit)["view"], one)
        self.assertIn("首次记录齐全", self.call(*audit, "--text", text=True))
        self.assertEqual([p.name for p in self.session.iterdir()], ["trace.sqlite"])
        self.call("audit-trace", self.session, "--check", "a" * 64, fail=True)
        self.call("--since", cut["checkpoint"], *args, fail=True)
        self.call("audit-book", self.session, fail=True)
        self.call("open-trace", self.session, path, fail=True)
        self.assertEqual(self.call(*audit)["view"], one)

    def test_malformed_inputs_do_not_write(self):
        path = self.base / "object"
        for invalid in (
            '{"windows":{},"windows":{"A":[0,1]}}',
            '{"windows":{"A":[0,NaN]}}',
            '{"windows":{"A":[0,1.0]}}',
            "[]",
            '{"windows":{"A\\u000a":[0,0]}}',
        ):
            path.write_text(invalid)
            self.call("open-trace", self.session, path, fail=True)
            self.assertFalse(self.session.exists())
        self.call("trace", path, "--before", -1, fail=True)
