"""The package copy changes only the top-level import of render."""

from copy import deepcopy
from decimal import localcontext
from itertools import permutations
import unittest

from corework.pairview import render


def row(side="north", **values):
    return dict(side=side, before=35, after=30, tail_delta=-1, late_delta=1, slower=[]) | values


class Integer(int):
    pass


class Label(str):
    pass


class Group(list):
    pass


class Record(dict):
    pass


class PairViewTests(unittest.TestCase):
    def reject(self, value):
        before = deepcopy(value)
        with self.assertRaises(ValueError) as exc:
            render(value)
        self.assertEqual(value, before)
        self.assertNotIn("unsafe", str(exc.exception))
        self.assertNotIn("\x1b", str(exc.exception))

    def test_example(self):
        self.assertEqual(render([row(slower=["w.2", "w.1"])]), "\n".join((
            "耗时核对 · 共 1 方",
            "从原始到达拍算到完成，含递交前等待。变化为后组减前组。",
            "仅核对所列数据，不授权任何操作，无法证明原因。",
            "",
            "[north] 总耗时  前组 35 拍 → 后组 30 拍（变化 -5 拍）",
            "  最慢耗时变化  -1 拍    超时件数变化  +1 件",
            "  变慢作业  [w.1]、[w.2]",
        )))

    def test_no_decision_from_totals(self):
        text = render([row("A", before=99, after=11, tail_delta=3, slower=["h"]),
                       row("a", before=71, after=69, late_delta=0)])
        for fragment in ("原始到达", "仅核对", "不授权", "无法证明原因", "+3 拍", "+1 件",
                         "[h]", "变慢作业  无"):
            self.assertIn(fragment, text)
        for claim in ("双赢", "批准", "可以执行"):
            self.assertNotIn(claim, text)

    def test_order_and_no_mutation(self):
        groups = [row("z", slower=["a", "Z", "0"]), row("Z", slower=["N"]), row("0")]
        expected = render(groups)
        self.assertIn("变慢作业  [0]、[Z]、[a]", expected)
        self.assertLess(expected.index("[0] 总"), expected.index("[Z] 总"))
        self.assertLess(expected.index("[Z] 总"), expected.index("[z] 总"))
        for perm in permutations(groups):
            values = list(perm)
            original = deepcopy(values)
            self.assertEqual(render(values), expected)
            self.assertEqual(values, original)
            other = [dict(reversed(r.items())) | dict(slower=r["slower"][::-1]) for r in values]
            self.assertEqual(render(other), expected)

    def test_signed_zero_and_no_relation_check(self):
        text = render([row("x", before=0, after=0, tail_delta=50, late_delta=-6,
                           slower=["x"])])
        self.assertIn("前组 0 拍 → 后组 0 拍（变化 0 拍）", text)
        self.assertIn("+50 拍", text)
        self.assertIn("-6 件", text)
        self.assertIn("变慢作业  [x]", text)
        text = render([row("y", before=1, after=2, late_delta=0, tail_delta=0)])
        self.assertIn("变化 +1 拍", text)
        self.assertIn("变化  0 件", text)
        self.assertNotIn("+0", text)

    def test_integer_size_and_decimal_context(self):
        with localcontext() as ctx:
            ctx.prec = 2
            big = 10**6000
            text = render([row(before=big, after=big+1, tail_delta=-big, late_delta=big)])
        digits = "1" + "0"*6000
        self.assertIn("前组 " + digits + " 拍", text)
        self.assertIn("后组 " + digits[:-1] + "1 拍", text)
        self.assertIn("变化 +1 拍", text)
        self.assertIn("-" + digits + " 拍", text)
        self.assertIn("+" + digits + " 件", text)

    def test_shapes_and_fields(self):
        for invalid in (None, 1, True, {}, "", (), [], [False], (row(),), [row(), []],
                        Group([row()]), [Record(row())], [row(extra=1)]):
            self.reject(invalid)
        for key in row():
            value = row()
            entry = value.pop(key)
            self.reject([value])
            self.reject([value | {Label(key): entry}])
        self.reject([row() | {"unsafe\n": 0}])

    def test_exact_numeric_types(self):
        for key in ("before", "after", "tail_delta", "late_delta"):
            for value in (False, True, 3.0, "1", None, [], {}, Integer(2), float("inf")):
                self.reject([row() | {key: value}])
        for key in ("before", "after"):
            self.reject([row() | {key: -1}])

    def test_ascii_identifiers(self):
        for name in ("0", "Z", "a_0.b-c", "0"+"-"*63):
            self.assertEqual(render([row(name, slower=[name])]).count("["+name+"]"), 2)
        for name in (None, True, 1, {}, [], Label("n"), "_z", "-b", ".", "x"*65,
                     " 1", "x ", "a/b", "a:b", "x]", "中", "é", "２", "a\n", ""):
            self.reject([row(name)])
            self.reject([row(slower=[name])])

    def test_terminal_controls(self):
        for code in (*range(32), *range(127, 160), 0x2028, 0x2029, 0x202E, 0x200D,
                     0x2067, 0xFEFF, 0xD800, 0xDFFF):
            text = "unsafe"+chr(code)+"end"
            self.reject([row(text)])
            self.reject([row(slower=[text])])

    def test_global_uniqueness(self):
        self.reject([row(), row()])
        self.reject([row(slower=["A", "A"])])
        self.reject([row("n", slower=["a", "b"]), row("s", slower=["c", "a"])])
        rows = [row("N", slower=["n"]), row("n", slower=["N"])]
        self.assertIn("共 2 方", render(rows))

    def test_lists_and_missing_slower(self):
        for invalid in (None, False, "n", 1, {}, Group(), ("x",), ["x", []]):
            self.reject([row(slower=invalid)])
        self.assertIn("变慢作业  无", render([row()]))

    def test_no_hidden_state_or_truncation(self):
        old = render([row()])
        rows = [row(str(i), slower=["j"+str(i)]) for i in range(4999, -1, -1)]
        rows.append(row("z", slower=["v"+str(i) for i in range(1000, -1, -1)]))
        text = render(rows)
        self.assertEqual(text.count("总耗时  "), 5001)
        self.assertEqual(text.count("变慢作业  "), 5001)
        self.assertIn("[v0]、[v1]、[v10]、[v100]、[v1000]", text)
        self.assertTrue(text.endswith("[v999]"))
        self.assertEqual(render([row()]), old)


if __name__ == "__main__":
    unittest.main()
