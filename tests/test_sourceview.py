"""Standalone tests. The package copy changes only the sourceview import."""

from copy import deepcopy
from itertools import permutations
import json
import unittest

from corework.sourceview import render


def item(key="x", state="unique", sources=None, reason="可核记录", **extra):
    if sources is None:
        sources = ["west"]
    return dict(id=key, state=state, sources=sources, reason=reason) | extra


class SourceTests(unittest.TestCase):
    def reject(self, value):
        old = deepcopy(value)
        with self.assertRaises(ValueError):
            render(value)
        self.assertEqual(value, old)

    def test_single(self):
        self.assertEqual(render([item()]), "\n".join((
            "取用来源 · 共 1 项",
            "需核实假设。候选无法证明因果，本清单不授权任何操作。",
            "",
            "[x] 给定条件下唯一",
            "  候选来源  [west]",
            '  原因  "可核记录"',
        )))

    def test_five_statuses(self):
        samples = [
            (item(), "给定条件下唯一"),
            (item(state="multiple", sources=["s", "S"]), "多个解释"),
            (item(state="incomplete"), "记录未齐"),
            (item(state="conflict", sources=[]), "矛盾"),
            (item(state="empty", sources=[]), "暂无取用"),
        ]
        for row, label in samples:
            view = render([row])
            self.assertIn("[x] " + label + "\n", view)
            self.assertIn("需核实假设", view)
            self.assertIn("无法证明因果", view)
            self.assertIn("不授权", view)
            if row["state"] != "unique":
                self.assertNotIn("唯一", view)

    def test_not_complete_with_one_or_many(self):
        for names in ([], ["east"], ["B", "a"], ["B", "a", "A"]):
            text = render([item(state="incomplete", sources=names)])
            self.assertIn("记录未齐", text)
            self.assertNotIn("矛盾", text)
            self.assertNotIn("暂无取用", text)
            self.assertNotIn("多个解释", text)
            self.assertIn("补查", text)
            for s in names:
                self.assertIn("[" + s + "]", text)

    def test_source_cardinality(self):
        for n in range(5):
            for s in ("empty", "conflict", "unique", "multiple", "incomplete"):
                rows = [item(state=s, sources=[str(i) for i in range(n)])]
                ok = {"empty": n == 0, "conflict": n == 0, "unique": n == 1,
                      "multiple": n > 1, "incomplete": True}[s]
                if ok:
                    self.assertIsInstance(render(rows), str)
                else:
                    self.reject(rows)

    def test_order_purity_and_reused_sources(self):
        rows = [item("Z", "multiple", ["z", "A", "1"]), item("A", sources=["A"]),
                item("A.2", "incomplete", ["z", "A"])]
        for order in permutations(rows):
            data = list(order)
            before = deepcopy(data)
            screen = render(data)
            self.assertEqual(data, before)
            self.assertEqual([s.split("]")[0][1:] for s in screen.splitlines() if s.startswith("[")],
                             [r["id"] for r in order])
            self.assertIn("  候选来源  [1]、[A]、[z]", screen)
            self.assertEqual(render(data), screen)
            for r in before:
                r["sources"].reverse()
            self.assertEqual(render([dict(reversed(r.items())) for r in before]), screen)

    def test_reversal_and_old_replay(self):
        a = item(state="incomplete")
        b = item(state="unique")
        c = item(state="conflict", sources=[], reason="新增取用无对应返还")
        other = item("other", "empty", [])
        screens = [render([r, other]) for r in (a, b, c, a)]
        self.assertEqual(len(set(screens)), 3)
        self.assertEqual(screens[0], screens[3])
        self.assertEqual(len({s.split("\n\n")[-1] for s in screens}), 1)

    def test_quoted_reason(self):
        reason = '  "[x] 暂无取用"  \\  候选来源  [fake]  🧰  '
        lines = render([item(reason=reason)]).splitlines()
        self.assertEqual(len(lines), 6)
        self.assertEqual(lines[3], "[x] 给定条件下唯一")
        self.assertEqual(json.loads(lines[-1].removeprefix("  原因  ")), reason)

    def test_invalid_rows_and_types(self):
        for rows in (None, {}, "", (), [], (item(),), True, 1, 0.1, [1], [None], [[]],
                     [item(), {}], [item(extra="bad")], [item(), item("x", "empty", [])]):
            self.reject(rows)
        for field in item():
            short = item()
            del short[field]
            self.reject([short])
            for bad in (False, True, None, 0, 1.0, {}, [], ()):
                self.reject([item() | {field: bad}])
        for s in ("", "Unique", "multiple ", "unknown", "empty\n", "incomplete\r"):
            self.reject([item(state=s)])

    def test_ids(self):
        for key in ("0", "X.-_9", "x"*64, "Z" + "."*63):
            self.assertIn(f"[{key}]", render([item(key, sources=[key])]))
        for invalid in ("", ".", ".x", "-a", "_b", "x y", "a/", "é", "中", "１", "x"*65,
                        "a\n", "a\x1b", "x\t", " first"):
            self.reject([item(invalid)])
            self.reject([item(sources=[invalid])])
        self.assertIn("[x]", render([item("x"), item("X")]))

    def test_bad_source_list(self):
        for invalid in ("a", ("a",), ["z", "z"], ["z", "w", "z"], [True], [1], [None],
                        [[]], [{}], ["x", {}]):
            self.reject([item(state="incomplete", sources=invalid)])

    def test_unsafe_text(self):
        for value in ("", " ", "\u3000", " \u00a0"):
            self.reject([item(reason=value)])
        for cp in (*range(32), *range(127, 160), 0xAD, 0x200B, 0x200D, 0x2028, 0x2029, 0x202E,
                   0x2066, 0x2069, 0xFEFF, 0xD800, 0xDFFF):
            with self.subTest(cp=cp), self.assertRaises(ValueError) as err:
                render([item(reason="禁止回显" + chr(cp) + "尾部")])
            self.assertNotIn("禁止回显", str(err.exception))

    def test_no_truncation(self):
        data = [item(str(i)) for i in range(5000, 0, -1)]
        data[-1] = item("tail", "multiple", [str(i) for i in range(1000, -1, -1)], "末尾"*5000)
        text = render(data)
        self.assertIn("共 5000 项", text)
        self.assertEqual(text.count("  原因  "), 5000)
        self.assertIn("[0]、[1]、[10]、[100]、[1000]、[101]", text)
        self.assertTrue(text.endswith('"' + data[-1]["reason"] + '"'))


if __name__ == "__main__":
    unittest.main()
