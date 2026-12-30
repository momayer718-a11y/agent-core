import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from corework.cli import main
from corework.contrastdemo import example


class ContrastCLI(unittest.TestCase):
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

    def test_demo(self):
        output = self.call("contrast-demo", text=True)
        self.assertIn("A5", output)
        self.assertIn("不授权", output)
        self.assertIn("只有行动不同", self.call("contrast-demo", "--unheard", text=True))
        self.assertEqual(self.call("contrast-demo", "--case"), example())
        payload = self.call("contrast-demo", "--json")
        self.assertEqual(
            payload["earlier"],
            self.call("contrast", self.case, "--before", 65, "--focus", "A5"),
        )
        self.assertEqual(
            payload["later"], self.call("contrast", self.case, "--before", 66, "--focus", "A5")
        )
        self.assertIn(
            "外部收齐", self.call("contrast", self.case, "--before", 65, "--text", text=True)
        )

    def test_full_book(self):
        self.case.write_text(json.dumps(self.call("contrast-demo", "--manifest")))
        head = self.call("open-contrast", self.book, self.case)["checkpoint"]
        self.assertIn("尚无登记", self.call("audit-contrast", self.book, "--text", text=True))
        for t, name in ((65, "first"), (66, "late")):
            self.case.write_text(json.dumps(self.call("contrast-demo", "--" + name)))
            args = ["extend-contrast", self.book, self.case, "--at", head, "--before", t]
            result = self.call(*args)
            self.assertFalse(result["replayed"])
            self.assertEqual(self.call(*args), {**result, "replayed": True})
            head = result["checkpoint"]
            self.assertEqual(
                self.call("audit-contrast", self.book, "--check", head)["view"]["complete"],
                t == 66,
            )
        self.call("audit-contrast", self.book, "--check", head, "--cut", 65, fail=True)
        self.assertIn(
            "仍缺",
            self.call(
                "audit-contrast", self.book, "--cut", 65, "--focus", "A5", "--text", text=True
            ),
        )
        self.assertIn(
            "完成用时",
            self.call("audit-contrast", self.book, "--focus", "A5", "--text", text=True),
        )

    def test_bad_inputs(self):
        self.call("--since", "0" * 64, "contrast-demo", fail=True)
        self.call("audit-contrast", self.book, fail=True)
        self.call("contrast", self.case, "--before", 1, "--focus", "absent", fail=True)
        for raw in (
            '{"events":[],"events":[],"order":{"s":["a"]}}',
            "{}",
            "[]",
            '{"unterminated"',
        ):
            self.case.write_text(raw)
            self.call("contrast", self.case, "--before", 1, fail=True)
