"""End-to-end command behavior including isolation from work credentials."""

import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from corework.cli import main
from corework.demo import example as plan
from corework.warning import example
from tests.test_returning import read, ref


class Commands(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.root = Path(d.name)
        self.book = self.root / "book"
        old, _ = example()
        self.profile = self.save("reference", ref())
        self.table = self.save("table", old)

    def save(self, name, obj):
        p = self.root / f"{name}.json"
        p.write_text(json.dumps(obj))
        return p

    def cli(self, *args, fail=False, raw=False):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = main([str(x) for x in args])
        if fail:
            self.assertEqual(code, 2, (args, out.getvalue(), err.getvalue()))
            self.assertTrue(err.getvalue())
            self.assertFalse(out.getvalue())
            return err.getvalue()
        self.assertEqual(code, 0, (args, err.getvalue()))
        self.assertFalse(err.getvalue())
        if raw:
            return out.getvalue()
        data = json.loads(out.getvalue())
        if data.get("advisory"):
            self.assertIs(data["execution_authorized"], False)
        return data

    def test_isolated_demo(self):
        self.assertIn("第 1 拍之前", self.cli("warning-demo", raw=True))
        demo = self.cli("warning-demo", "--json")
        self.assertEqual(demo["score"]["first"], [1])
        self.assertEqual(demo["score"]["saved"], 1)
        self.assertEqual(demo["score"]["cost"], 0)
        self.assertIn("return_levels", self.cli("profile", self.profile, "--confirm-return"))
        self.assertNotIn("return_levels", self.cli("profile", self.profile))
        self.assertFalse(self.book.exists())

    def test_before_and_after(self):
        feed = self.save("feed", read(1, 3))
        self.assertIn(
            "不授予权限", self.cli("watch", self.profile, feed, "--before", 1, raw=True)
        )
        self.assertEqual(
            self.cli("watch", self.profile, feed, "--before", 0, "--json")["latest"], {}
        )
        self.assertFalse(self.book.exists())
        base = self.cli("open-book", self.book, self.table, self.profile, "--confirm-return")
        s = base["checkpoint"]
        self.cli("advise", self.book, "first", "west", "--at", s, fail=True)
        self.cli("prepare", self.book, feed, "--tick", 0, "--at", s, fail=True)
        frame = self.cli("prepare", self.book, feed, "--tick", 1, "--at", s)
        issued = self.cli("advise", self.book, "first", "west", "--at", frame["checkpoint"])
        self.assertIsNone(issued["output"])
        self.assertEqual(issued["prepared_at"], frame["checkpoint"])
        self.assertEqual(issued["basis"]["output"], "ok")
        self.assertTrue(
            self.cli("prepare", self.book, feed, "--tick", 1, "--at", s)["replayed"]
        )
        self.assertIn("未收反馈", self.cli("audit-book", self.book, "--text", raw=True))
        args = [
            "feedback",
            self.book,
            "first",
            "wrong",
            "--tick",
            2,
            "--at",
            issued["checkpoint"],
        ]
        done = self.cli(*args)
        self.assertTrue(self.cli(*args)["replayed"])
        info = self.cli("audit-book", self.book, "--check", s)
        self.assertEqual(info["checkpoint"], done["checkpoint"])
        self.assertIn(
            "请求出现前已经标出", self.cli("audit-book", self.book, "--text", raw=True)
        )
        self.assertEqual(info["first_error"]["verdict"], "flagged")
        self.cli("audit-book", self.book, "--check", "0" * 64, fail=True)

    def test_composed_with_workspace_without_inheriting_authority(self):
        attrs = self.save("plan", plan())
        ws = self.root / "workspace"
        ws.mkdir()
        self.cli("--root", ws, "init", attrs)
        before = self.cli("--root", ws, "status")
        original = (ws / "corework.sqlite").read_bytes()
        self.cli("--root", ws, "open-book", ws, self.table, self.profile, fail=True)
        self.cli("--root", ws, "open-book", self.book, self.table, self.profile)
        self.cli(
            "--root", ws, "--since", before["checkpoint"], "audit-book", self.book, fail=True
        )
        self.assertEqual(before, self.cli("--root", ws, "status"))
        self.assertEqual(original, (ws / "corework.sqlite").read_bytes())
        self.assertEqual({p.name for p in self.book.iterdir()}, {"advice.sqlite"})

    def test_horizon_and_bad_data(self):
        f = self.save(
            "automaton",
            {
                "starts": ["a", "b"],
                "history": [],
                "model": {"a": {"q": ["x", "a"]}, "b": {"q": ["y", "b"]}},
            },
        )
        self.assertEqual(self.cli("horizon", f)["word"], ["q"])
        f.write_text('{"samples":[],"samples":[]}')
        self.cli("profile", f, fail=True)
        f.write_text('[{"source":"\\\\u001bhidden","tick":1,"seen":1,"value":0}]')
        err = self.cli("watch", self.profile, f, "--before", 2, fail=True)
        self.assertNotIn("\x1b", err)
        self.assertNotIn("hidden", err)
        self.cli("--since", "0" * 64, "warning-demo", fail=True)
