import json
import unittest
from contextlib import redirect_stderr, redirect_stdout
from copy import deepcopy
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory

from corework.cli import main
from corework.contrastbook import extend_contrast, inspect_contrast, open_contrast
from corework.contrastscope import compare_scope, declare, example, explain_scope


class Label(str):
    pass


class Scope(unittest.TestCase):
    def setUp(self):
        self.case, self.scope = example()
        self.pin = declare(self.scope)["scope_id"]

    def report(self, t=10):
        return compare_scope(self.case, self.scope, t, expect=self.pin)

    def test_harm_survives_aggregation(self):
        old = deepcopy([self.case, self.scope])
        ans = self.report()
        self.assertEqual([self.case, self.scope], old)
        self.assertFalse(ans["execution_authorized"])
        self.assertEqual(ans["state"], "matched")
        self.assertEqual(ans["summary"]["primary"]["change"], -2)
        self.assertEqual(ans["summary"]["others"]["change"], 3)
        self.assertEqual(ans["summary"]["all"]["change"], 1)
        self.assertEqual(ans["summary"]["all"]["harmed"], ["C"])
        self.assertEqual(ans["summary"]["by_side"]["C"]["change"], [3, 3, 1])
        self.assertEqual(ans["summary"]["all"]["slower"], ["c"])
        self.assertIn("全部（A、B、C）合计 +1 拍", explain_scope(ans))

    def test_external_readiness_is_not_in_scope_pin(self):
        x = self.report()
        value = self.scope["conditions"]["right"]["rank"]["a"]
        value[1] = 9
        y = self.report()
        self.assertEqual(x["scope_id"], y["scope_id"])
        self.assertNotEqual(x["evidence"], y["evidence"])
        self.assertEqual(x["timeline"], y["timeline"])
        self.assertEqual(x["summary"], y["summary"])

    def test_same_records_wrong_order_and_missing_do_not_leak_costs(self):
        old = self.report()
        del self.scope["conditions"]["left"]["service"]["c"]
        new = self.report()
        self.assertEqual(old["timeline"], new["timeline"])
        self.assertEqual(new["state"], "unknown")
        self.assertIsNone(new["view"])
        self.assertIsNone(new["summary"])
        self.scope["conditions"]["right"]["rank"]["a"] = [4, 0]
        changed = self.report()
        self.assertEqual(changed["state"], "different")
        self.assertEqual(changed["conditions"]["different"], 1)
        self.assertEqual(changed["conditions"]["unknown"], 1)
        self.assertEqual(changed["conditions"]["first_difference"]["id"], "a")
        self.assertNotIn("总耗时", explain_scope(changed))

    def test_strict_receipt_clock_even_after_work_is_done(self):
        facts = self.scope["conditions"]["right"]["service"]
        facts["a"] = [3, 10]
        earlier = self.report()
        facts["a"] = None
        self.assertEqual(earlier, self.report())
        facts["a"] = [5, 11]
        self.assertEqual(earlier, self.report(10))
        self.assertEqual("unknown", self.report(11)["state"])
        self.assertEqual("different", self.report(12)["state"])
        facts["a"] = [3, 12]
        self.assertEqual("matched", self.report(13)["state"])

    def test_no_scope_substitution(self):
        pristine = deepcopy(self.scope)
        for key, value in (
            ("primary", ["A"]),
            ("limits", {"A": 5, "B": 2, "C": 2}),
            ("required", ["rank", "service", "extra"]),
        ):
            self.scope = {**pristine, key: value}
            with self.assertRaises(ValueError):
                self.report()
        self.scope = pristine
        self.scope["required"].reverse()
        self.scope["primary"].reverse()
        self.assertEqual(self.pin, self.report()["scope_id"])

    def test_missing_and_additional_sides(self):
        self.case["order"].pop("C")
        self.case["events"] = [e for e in self.case["events"] if e["id"] != "c"]
        x = self.report()
        self.assertEqual(x["state"], "different")
        self.assertEqual(x["missing_sides"], ["C"])
        self.assertIsNone(x["summary"])
        self.case["order"]["D"] = ["c"]
        self.assertEqual(self.report()["extra_sides"], ["D"])

    def test_mismatched_work_and_arrivals(self):
        self.case["order"]["B"] = ["more", "b"]
        self.assertEqual(self.report()["changed_order"], ["B"])
        self.case["order"]["B"] = ["b"]
        for e in self.case["events"]:
            if e["id"] == "b" and e["arm"] == "right" and e["kind"] == "arrive":
                e["value"] = 7
        x = self.report()
        self.assertEqual(x["different_arrivals"], ["b"])
        self.assertIsNone(x["summary"])
        self.assertEqual(self.report(8)["state"], "incomplete")

    def test_no_other_declared(self):
        self.scope["primary"] = ["A", "B", "C"]
        x = compare_scope(self.case, self.scope, 10)
        self.assertIsNone(x["summary"]["others"])
        self.assertIn("没有列出其他方", explain_scope(x))

    def test_incomplete_all_cuts(self):
        for cut in range(10):
            ans = self.report(cut)
            self.assertIsNone(ans["view"])
            self.assertIsNone(ans["summary"])
            self.assertEqual(ans["state"], "incomplete" if cut else "unknown")
            shortened = {
                **self.case,
                "events": [e for e in self.case["events"] if e["seen"] < cut],
            }
            self.assertEqual(ans, compare_scope(shortened, self.scope, cut))

    def test_reject_bad_metadata(self):
        for key, x in (
            ("primary", []),
            ("primary", ["X"]),
            ("primary", ["A", "A"]),
            ("required", [Label("x")]),
            ("required", []),
            ("limits", {"A": 0}),
            ("limits", {"A": 1, "B": True, "C": 1}),
            ("limits", {"A": 1, "B": 1, "C": 1, "D": 1}),
            ("required", ["s"] * 17),
            ("order", {}),
            ("conditions", {"left": {}, "right": {}, "extra": {}}),
            ("conditions", {"left": {"x": {}}, "right": {}}),
            ("conditions", {"left": {"rank": {"outside": [1, 3]}}, "right": {}}),
        ):
            with self.assertRaises(ValueError):
                declare({**self.scope, key: x})
        for x in (
            [1, False],
            [0, 2**63 - 1],
            [-1, 3],
            [1, 2, 4],
            (1, 2),
            {},
            [1.0, 9],
            [True, 8],
        ):
            self.scope["conditions"]["left"]["rank"]["a"] = x
            with self.assertRaises(ValueError):
                self.report(0)

    def test_limit_is_strict(self):
        self.scope["limits"]["C"] = 4
        new = compare_scope(self.case, self.scope, 10)
        self.assertEqual(new["summary"]["by_side"]["C"]["change"][-1], 0)
        self.assertTrue(new["summary"]["by_side"]["C"]["harmed"])

    def test_cli_and_old_cut_stability(self):
        def cmd(*args, fail=False, text=False):
            stream = StringIO()
            with redirect_stdout(stream), redirect_stderr(StringIO()):
                status = main(list(map(str, args)))
            if fail:
                self.assertEqual(status, 2)
                self.assertEqual(stream.getvalue(), "")
                return
            self.assertEqual(status, 0)
            return stream.getvalue() if text else json.loads(stream.getvalue())

        with TemporaryDirectory() as root:
            path = Path(root)
            case, scope, book = path / "case.json", path / "scope.json", path / "book"
            case.write_text(json.dumps(cmd("scope-demo", "--case")))
            scope.write_text(json.dumps(cmd("scope-demo", "--scope")))
            self.assertEqual(cmd("scope-id", scope)["scope_id"], self.pin)
            options = ("--scope", scope, "--expect-scope", self.pin)
            self.assertEqual(
                cmd("contrast", case, "--before", 10, *options), cmd("scope-demo", "--json")
            )
            self.assertIn("其余各方", cmd("scope-demo", text=True))
            cmd("contrast", case, "--before", 10, "--expect-scope", self.pin, fail=True)
            cmd(
                "contrast",
                case,
                "--before",
                10,
                "--scope",
                scope,
                "--expect-scope",
                "f" * 64,
                fail=True,
            )
            o = open_contrast(book, {"order": self.case["order"]})
            cmd("audit-contrast", book, *options, fail=True)
            first = [e for e in self.case["events"] if e["seen"] < 9]
            old = extend_contrast(book, o["checkpoint"], first, 9)
            old_output = inspect_contrast(book)
            extend_contrast(book, old["checkpoint"], self.case["events"][len(first) :], 10)
            first_result = cmd(
                "audit-contrast", book, "--cut", 9, "--check", old["checkpoint"], *options
            )
            self.assertIsNone(first_result["view"])
            self.assertEqual(first_result["scope"]["state"], "incomplete")
            later = cmd("audit-contrast", book, *options)
            direct = cmd("scope-demo", "--json")
            self.assertEqual(later["scope"], {k: v for k, v in direct.items() if k != "view"})
            self.assertEqual(later["view"], direct["view"])
            self.assertIn(
                "查看 c",
                cmd("audit-contrast", book, *options, "--text", "--focus", "c", text=True),
            )
            self.assertEqual(inspect_contrast(book, cut=9), old_output)
