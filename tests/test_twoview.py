"""Replace just the import of render for a packaged copy."""

from copy import deepcopy
from itertools import product
import unittest

from corework.twoview import render


def item(name="x", local=True, action=False, seen=None):
    return dict(id=name, local=local, action=action, seen=seen)


class Label(str):
    pass


class Tick(int):
    pass


class Records(list):
    pass


class Entry(dict):
    pass


class TwoViewTests(unittest.TestCase):
    def invalid(self, rows):
        old = deepcopy(rows)
        with self.assertRaises(ValueError) as problem:
            render(rows)
        self.assertEqual(old, rows)
        self.assertNotIn("unsafe", str(problem.exception))
        self.assertNotIn("\x1b", str(problem.exception))

    def test_empty(self):
        text = render([])
        self.assertIs(type(text), str)
        for part in ("共 0 件", "暂无记录", "仅复核", "不能证明原因", "不授权"):
            self.assertIn(part, text)
        self.assertNotIn("不同", text)
        self.assertNotIn("逐件相同", text)

    def test_exact(self):
        self.assertEqual(render([item()]), "\n".join((
            "两处决定对照 · 共 1 件",
            "仅复核当时的经历和行动，不能证明原因，不授权任何操作。",
            "本方经历  逐件相同",
            "主动等待  第一处已见不同在第 1 件，最早位置已确定",
            "第 1 件 [x]  本方经历 相同  行动（主动等待） 不同  外部收齐 未决",
        )))

    def test_independent_cells(self):
        words = {True: "相同", False: "不同", None: "未决"}
        for local, action, seen in product(words, words, (0, 17, 2**63-1, None)):
            text = render([item("j", local, action, seen)])
            line = text.splitlines()[-1]
            self.assertIn("本方经历 "+words[local], line)
            self.assertIn("行动（主动等待） "+words[action], line)
            self.assertTrue(line.endswith("外部收齐 "+("未决" if seen is None else f"第 {seen} 拍")))

    def test_first_gap_is_independent(self):
        data = [item("z", None, True, None), item("a", True, False, 7),
                item("b", False, None, 1), item("d", False, False, 8)]
        text = render(data).splitlines()
        self.assertEqual(text[2], "本方经历  第一处已见不同在第 3 件，此前第 1 件仍未决，最早位置未定")
        self.assertEqual(text[3], "主动等待  第一处已见不同在第 2 件，最早位置已确定")
        self.assertEqual([x.split("[")[1].split("]")[0] for x in text[4:]], ["z", "a", "b", "d"])

    def test_multiple_gaps_and_no_difference(self):
        text = render([item("a", True, None), item("b", None, None), item("c", None, False)])
        self.assertIn("本方经历  尚未见不同，第 2 件起有未决记录", text)
        self.assertIn("此前第 1 件仍未决", text)
        self.assertNotIn("逐件相同", text)

    def test_late_resolution_and_old_replay(self):
        old = [item("a", None, False), item("b", False, False, 5)]
        temporary = render(old)
        updated = render([item("a", False, False, 12), old[1]])
        clean = render([item("a", True, False, 12), old[1]])
        self.assertIn("最早位置未定", temporary)
        self.assertIn("本方经历  第一处已见不同在第 1 件，最早位置已确定", updated)
        self.assertIn("本方经历  第一处已见不同在第 2 件，最早位置已确定", clean)
        self.assertEqual(render(old), temporary)

    def test_no_mutation_or_key_order(self):
        values = [item("B", True, False, 33), item("a", None, None, 33), item("2", False, True, 3)]
        orig = deepcopy(values)
        first = render(values)
        self.assertEqual(values, orig)
        self.assertEqual(first, render([dict(reversed(r.items())) for r in values]))
        self.assertNotEqual(first, render(values[::-1]))

    def test_shapes(self):
        for value in (None, True, 0, 0.1, "s", (), {}, Records(), [None], [1], [[]], [{}],
                      [Entry(item())], [item(), item()], [item() | {"extra": None}]):
            self.invalid(value)
        for field in item():
            partial = item()
            cell = partial.pop(field)
            self.invalid([partial])
            self.invalid([partial | {Label(field): cell}])
            self.invalid([partial | {3: cell}])

    def test_boolean_and_tick_types(self):
        for field in ("local", "action"):
            for x in (1, 0, 0.0, 1.0, Tick(1), "true", [], {}, ()):
                self.invalid([item() | {field: x}])
        for x in (True, False, Tick(2), 1.0, "0", -1, 2**63, 10**6000, [], {}, ()):
            self.invalid([item(seen=x)])

    def test_id_and_controls(self):
        for name in ("a", "2", "A._-9", "n"+"_"*63):
            self.assertIn("["+name+"]", render([item(name)]))
        self.assertEqual(len(render([item("A"), item("a")]).splitlines()), 6)
        for bad in (True, 0, None, [], {}, "", ".", "-s", "_1", "汉", "９", "é", "x ",
                    "]", "x/b", "x:y", "x"*65, Label("n"), "x\n"):
            self.invalid([item(bad)])
        for cp in (*range(32), *range(127, 160), 0x200B, 0x2028, 0x2029, 0x202E, 0x2066,
                   0xFEFF, 0xD800, 0xDFFF):
            self.invalid([item("unsafe"+chr(cp)+"end")])

    def test_validate_after_first_fork(self):
        prefix = [item("a", False, False, 1), item("b", None, True, None)]
        for row in (item("a"), item("tail", 1), item("tail", seen=-2), item("unsafe\t")):
            self.invalid(prefix+[row])

    def test_no_truncation(self):
        rows = [item(str(i), True, True, 10) for i in range(5000, 0, -1)]
        rows[-1].update(local=False, action=None)
        text = render(rows)
        self.assertIn("第一处已见不同在第 5000 件", text)
        self.assertIn("第 5000 件起有未决记录", text)
        self.assertEqual(text.count("外部收齐"), 5000)
        self.assertIn("第 5000 件 [1]", text.splitlines()[-1])


if __name__ == "__main__":
    unittest.main()
