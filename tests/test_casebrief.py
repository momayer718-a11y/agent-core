"""Standalone tests. Packagers change only the import of render."""

from contextlib import redirect_stdout, redirect_stderr
from copy import deepcopy
from io import StringIO
from itertools import product
import unittest

from corework.casebrief import render


def item(**changes):
    row = dict(id="x", state="ambiguous", support=["z", "a"], against=["b"], pending=[], single=None)
    row.update(changes)
    return row


class Word(str):
    pass


class Items(list):
    pass


class Record(dict):
    pass


class Number(int):
    pass


class CaseBriefTests(unittest.TestCase):
    def reject(self, rows):
        old = deepcopy(rows)
        with self.assertRaises(ValueError) as failure:
            render(rows)
        self.assertEqual(rows, old)
        self.assertNotIn("unsafe", str(failure.exception))
        self.assertNotIn("\x1b", str(failure.exception))

    def test_empty(self):
        report = render([])
        self.assertIs(type(report), str)
        self.assertIn("共 0 件", report)
        self.assertIn("暂无工作记录", report)
        self.assertIn("不授权", report)

    def test_readable_case(self):
        self.assertEqual(render([item()]), "\n".join((
            "交接复核 · 共 1 件",
            "仅展示所给记录，不证明原因，不授权操作。",
            "第 1 件 [x]  状态 说法间分歧或未覆盖  支持 z、a  反面 b  待核 无  单件偏离 未定",
        )))

    def test_all_states_and_marks(self):
        states = dict(missing="条件缺证", unseen="没有先例", consistent="各组合都只见获益",
                      opposed="各组合都仅见无益或受损", ambiguous="说法间分歧或未覆盖",
                      conflict="同条件结论冲突")
        marks = {True: "前后均照旧且仅此件偏离", False: "已证实不属于单件偏离", None: "未定"}
        for state, mark in product(states, marks):
            line = render([item(state=state, single=mark)]).splitlines()[-1]
            self.assertIn("状态 "+states[state]+"  支持 z、a  反面 b  待核 无", line)
            self.assertTrue(line.endswith("单件偏离 "+marks[mark]))

    def test_columns_may_overlap(self):
        row = item(id="A", state="unseen", support=["A", "x"], against=["x", "A"], pending=["A"])
        other = item(id="a", support=row["against"], pending=row["support"])
        lines = render([row, other]).splitlines()
        self.assertIn("[A]  状态 没有先例  支持 A、x  反面 x、A  待核 A", lines[2])
        self.assertIn("[a]  状态 说法间分歧或未覆盖  支持 x、A  反面 b  待核 A、x", lines[3])

    def test_limits_and_order(self):
        ids = ["z", "A._-0", "3", "a", "Z"*64]
        rows = [item(id=x, support=ids, pending=ids[::-1]) for x in ids]
        for i, line in enumerate(render(rows).splitlines()[2:], 1):
            self.assertTrue(line.startswith(f"第 {i} 件 [{ids[i-1]}]"))
            self.assertIn("支持 "+"、".join(ids)+"  反面 b  待核 "+"、".join(ids[::-1]), line)

    def test_purity_and_reopening(self):
        joint = ["j", "K"]
        rows = [item(support=joint, pending=joint)]
        original = deepcopy(rows)
        out, err = StringIO(), StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            early = render(rows)
            self.assertNotEqual(early, render([item(support=joint, pending=[], single=True)]))
            self.assertEqual(render([dict(reversed(rows[0].items()))]), early)
            self.assertEqual(render(rows), early)
        self.assertEqual(rows, original)
        self.assertIs(rows[0]["support"], joint)
        self.assertIs(rows[0]["pending"], joint)
        self.assertEqual(out.getvalue()+err.getvalue(), "")

    def test_containers(self):
        for bad in (None, 0, True, {}, (), "x", Items(), Items([item()])):
            self.reject(bad)
        for bad in (None, 1, False, [], "x", (item(),), Record(item())):
            self.reject([bad])
        for key in ("support", "pending", "against"):
            for bad in (None, 1, True, "a", {}, ("a",), Items(), Items(["x"])):
                self.reject([item(**{key: bad})])

    def test_keys(self):
        for key in item():
            row = item()
            value = row.pop(key)
            self.reject([row])
            row[Word(key)] = value
            self.reject([row])
        self.reject([item(extra=True)])
        row = item()
        row[3] = "extra"
        self.reject([row])

    def test_identifiers(self):
        invalid = [None, False, 0, [], {}, Word("a"), "", "_a", ".a", "-a", "9"*65,
                   " a", "a ", "作业", "１", "x/y", "a、b", "unsafe\x1b[31m", "a\n", "a\tb",
                   "a\r", "a\0", "x\x9b1m", "a\u202eb", "a\u2028", "a\udfff"]
        for value in invalid:
            self.reject([item(id=value)])
            for key in ("support", "against", "pending"):
                self.reject([item(**{key: ["z", value]})])

    def test_duplicate_scopes(self):
        self.reject([item(), item(id="X"), item(state="opposed")])
        for key in ("support", "against", "pending"):
            self.reject([item(**{key: ["A", "a", "A"]})])

    def test_bad_state_or_mark(self):
        for bad in ("", "Conflict", "other", "missing ", "unsafe\n", None, True, 0,
                    [], {}, Word("conflict")):
            self.reject([item(state=bad)])
        for bad in (0, 1, -1, 0.0, 1.0, "true", Number(1), [], {}):
            self.reject([item(single=bad)])

    def test_long_lists_and_final_error(self):
        names = [f"job.{j}" for j in range(4000, -1, -1)]
        row = item(support=names, pending=names[::-1])
        line = render([row]).splitlines()[-1]
        self.assertIn("支持 "+"、".join(names)+"  反面 b  待核 "+"、".join(names[::-1]), line)
        rows = [item(id=x) for x in names]
        lines = render(rows).splitlines()
        self.assertEqual(len(lines), 4003)
        self.assertIn("第 4001 件 [job.0]", lines[-1])
        self.reject(rows+[item(id="last", pending=names+["job.123"])])


if __name__ == "__main__":
    unittest.main()
