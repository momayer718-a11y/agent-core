import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from corework.balancedemo import example
from corework.cli import main


class BalanceCLI(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.book = self.root / "book"
        self.case = self.root / "case.json"
        self.case.write_text(json.dumps(example()))

    def call(self, *args, text=False, fail=False):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            rc = main(list(map(str, args)))
        if fail:
            self.assertEqual(rc, 2)
            self.assertFalse(out.getvalue())
            self.assertNotIn(str(self.root), err.getvalue())
            return err.getvalue()
        self.assertEqual(rc, 0, err.getvalue())
        self.assertFalse(err.getvalue())
        return out.getvalue() if text else json.loads(out.getvalue())

    def test_explanation(self):
        c = self.call("balance-demo", "--case")
        self.assertEqual(c, example())
        self.assertIn("q3 和 q5", self.call("balance-demo", text=True))
        self.assertEqual(
            self.call("balance", self.case, "--before", 28, "--focus", "q5"),
            self.call("balance-demo", "--json")["late"],
        )
        for cut in (1, 27):
            self.assertIn(
                "未齐", self.call("balance", self.case, "--before", cut, "--text", text=True)
            )

    def test_handoff(self):
        case = example()
        e = case.pop("events")
        self.case.write_text(json.dumps(case))
        o = self.call("open-balance", self.book, self.case)
        self.assertIn("仅固定", self.call("audit-balance", self.book, "--text", text=True))
        self.case.write_text(json.dumps(e))
        options = [
            "extend-balance",
            self.book,
            self.case,
            "--at",
            o["checkpoint"],
            "--before",
            28,
        ]
        a = self.call(*options)
        self.assertTrue(self.call(*options)["replayed"])
        b = self.call("audit-balance", self.book, "--cut", 28, "--check", a["checkpoint"])
        self.assertEqual(b["view"]["verdict"]["net"], 8)
        self.assertFalse(b["execution_authorized"])
        text = self.call("audit-balance", self.book, "--focus", "q5", "--text", text=True)
        self.assertIn("[q5] 到达时已返还　q2", text)
        self.assertIn("不授权", text)

    def test_refusals_and_duplicate_json_fields(self):
        self.call("--since", "1" * 64, "balance-demo", fail=True)
        self.call("balance", self.case, "--before", -1, fail=True)
        self.call("balance", self.case, "--before", 30, "--focus", "bogus", fail=True)
        self.call("audit-balance", self.book, fail=True)
        self.case.write_text('{"capacity":1,"capacity":2}')
        self.assertIn("duplicate", self.call("balance", self.case, "--before", 1, fail=True))
        self.call("open-balance", self.book, self.case, fail=True)
        self.assertFalse(self.book.exists())
