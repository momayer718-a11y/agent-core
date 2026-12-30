import contextlib
import json
import tempfile
import unittest
from io import StringIO
from pathlib import Path

from corework.cli import main
from corework.precedentdemo import demo


class CLI(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.book = self.root / "book"
        for k in ("case", "first", "late", "plan", "timeline", "scope"):
            (self.root / k).write_text(json.dumps(demo(k)), encoding="utf8")

    def call(self, *args, fail=False, text=False):
        out, err = StringIO(), StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = main(list(map(str, args)))
        self.assertEqual(code, 2 if fail else 0, err.getvalue())
        if fail:
            self.assertFalse(out.getvalue())
            self.assertTrue(err.getvalue())
        else:
            self.assertFalse(err.getvalue())
            return out.getvalue() if text else json.loads(out.getvalue())

    def test_demo(self):
        self.assertIn("一件下游", self.call("precedent-demo", text=True))
        for key in ("json", "plan", "first", "late", "case", "scope", "timeline"):
            self.assertEqual(self.call("precedent-demo", "--" + key), demo(key))

    def test_cut(self):
        mark = self.call("precedent-plan", self.root / "plan")["plan_id"]
        op = self.call("open-precedent", self.book, self.root / "plan")
        self.assertIn("尚未", self.call("audit-precedent", self.book, "--text", text=True))
        first = self.call(
            "extend-precedent",
            self.book,
            self.root / "first",
            "--at",
            op["checkpoint"],
            "--before",
            130,
        )
        last = self.call(
            "extend-precedent",
            self.book,
            self.root / "late",
            "--at",
            first["checkpoint"],
            "--before",
            131,
        )
        self.assertEqual(last["plan_id"], mark)
        for t in (130, 131):
            view = self.call(
                "audit-precedent",
                self.book,
                "--cut",
                t,
                "--check",
                first["checkpoint"],
                "--focus",
                "I",
                "--expect-plan",
                mark,
            )
            raw = self.call(
                "precedent",
                self.root / "case",
                "--before",
                t,
                "--focus",
                "I",
                "--expect-plan",
                mark,
            )
            self.assertEqual(view["view"], raw)
        self.call(
            "audit-precedent", self.book, "--check", last["checkpoint"], "--cut", 130, fail=True
        )
        self.call("audit-precedent", self.book, "--expect-plan", op["checkpoint"], fail=True)
        text = self.call("audit-precedent", self.book, "--text", "--focus", "I", text=True)
        self.assertIn(last["checkpoint"], text)
        self.assertIn("慢件 c", text)
        self.assertIn(
            "各组合",
            self.call("precedent", self.root / "case", "--before", 131, "--text", text=True),
        )

    def test_pair_rebuild(self):
        args = [
            "pair-precedent",
            self.root / "plan",
            "I",
            self.root / "timeline",
            self.root / "scope",
            "--ready",
            100,
            "--seen",
            100,
        ]
        self.assertIn(self.call(*args), demo("first"))
        args[2] = "F"
        self.call(*args, fail=True)
        args[2] = "I"
        scope = demo("scope")
        scope["primary"] = ["A"]
        (self.root / "scope").write_text(json.dumps(scope))
        self.call(*args, fail=True)

    def test_duplicate_json_keys(self):
        (self.root / "data").write_text('{"plan":{}, "plan":{}}')
        self.call("precedent", self.root / "data", "--before", 1, fail=True)
        self.call("--since", "old", "precedent-demo", fail=True)

    def test_negative_and_early_cut(self):
        for t in (-1, 70):
            self.call("precedent", self.root / "case", "--before", t, "--focus", "I", fail=True)
