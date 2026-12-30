"""Standalone contract tests. The package integration only changes the import."""

from copy import deepcopy
from itertools import permutations
import json
import unittest

from corework.notices import render


def row(key="a", state="hold", **changes):
    return dict(query=key, state=state, signals=[], reason="请核对旧记录") | changes


class NoticesTests(unittest.TestCase):
    def reject(self, value):
        before = deepcopy(value)
        with self.assertRaises(ValueError):
            render(value)
        self.assertEqual(value, before)

    def test_mixed_screen(self):
        items = [row("z", signals=["q", "B"]), row("a", "pass"), row("q", "unknown")]
        self.assertEqual(render(items), """旧判断建议 · 共 3 项 · 暂缓 1 项 · 依据不足 1 项 · 仍可参考 1 项
仅为建议，不授予权限，不改变已有的收件或复用结论。

[z] 暂缓
  信号  [B]、[q]
  原因  "请核对旧记录"

[a] 仍可参考
  信号  未列出
  原因  "请核对旧记录"

[q] 依据不足
  信号  未列出
  原因  "请核对旧记录"
""".rstrip())

    def test_order_and_purity(self):
        base = [row("Z", signals=["z", "a", "0"]),
                row("x", "unknown", signals=["z", "a"]), row("A", "pass")]
        for order in permutations(base):
            items = list(order)
            original = deepcopy(items)
            text = render(items)
            body = [line.split("]")[0][1:] for line in text.splitlines() if line.startswith("[")]
            self.assertEqual(body, [x["query"] for x in items])
            self.assertEqual(items, original)
            self.assertEqual(text, render(items))
            for entry in original:
                entry["signals"].reverse()
            flipped = [dict(reversed(list(x.items()))) for x in original]
            self.assertEqual(text, render(flipped))
            self.assertIn("[0]、[a]、[z]", text)

    def test_single_status_is_advisory(self):
        for state, label in (("hold", "暂缓"), ("pass", "仍可参考"), ("unknown", "依据不足")):
            view = render([row("x", state)])
            self.assertIn("仅为建议，不授予权限", view)
            self.assertIn(f"[x] {label}\n", view)
            self.assertIn(f"{label} 1 项", view)
            self.assertIn("信号  未列出", view)
            self.assertFalse(view.endswith("\n"))

    def test_reason_is_data(self):
        message = '  "许可" \\ [a] 仍可参考  原因  读数缺失 🧰  '
        view = render([row("x", "unknown", reason=message)])
        self.assertEqual(len(view.splitlines()), 6)
        self.assertEqual(view.splitlines()[3], "[x] 依据不足")
        self.assertEqual(json.loads(view.splitlines()[-1].removeprefix("  原因  ")), message)
        self.assertIn("读数缺失 🧰", view)

    def test_reopen_and_local_change(self):
        rows = [row("x"), row("y", "pass"), row("z", "unknown", signals=["s"])]
        old = render(rows)
        rows[0] = row("x", "pass", reason="收到同一时点的补充记录")
        recent = render(rows)
        self.assertEqual(old.splitlines()[6:], recent.splitlines()[6:])
        self.assertIn("[x] 仍可参考", recent)
        self.assertIn("[x] 暂缓", old)
        rows[0] = row("x")
        self.assertEqual(render(rows), old)

    def test_fields_and_containers(self):
        for sample in (None, {}, True, 0, "a", (row(),), [], [1], [None], [[]],
                       [row(extra="x")], [row(), {}], [row(), row("b"), "c"]):
            self.reject(sample)
        for field in row():
            part = row()
            del part[field]
            self.reject([part])
            for bad in (None, 1, True, False, {}, 1.5, [], ()):
                if field == "signals" and bad == []:
                    continue
                with self.subTest(field=field, bad=bad):
                    self.reject([row() | {field: bad}])

    def test_ids(self):
        for name in ("z", "7a.-_9", "a"*64, "A" + "_"*63):
            self.assertIn(f"[{name}] 暂缓", render([row(name, signals=[name])]))
        for bad in ("", " ", "a b", ".x", "_x", "-x", "X"*65, "a/b", "a\n", "Ｃ", "é", "项"):
            self.reject([row(bad)])
            self.reject([row("b", "unknown", signals=[bad])])
        self.reject([row("x"), row("X"), row("x", "pass")])
        self.assertIn("[X] 暂缓", render([row("x"), row("X")]))

    def test_states(self):
        for state in ("", "Hold", "pass ", "verified", "unknown\n", "paused"):
            self.reject([row("x", state)])
        self.reject([row(state="pass", signals=["one"])])

    def test_signals(self):
        for signals in ("item", ("one",), ["a", "a"], [None], [True], ["x", []], [1], [{}]):
            for state in ("hold", "unknown"):
                self.reject([row(state=state, signals=signals)])
        a = row("a", signals=["shared"])
        b = row("b", "unknown", signals=["shared"])
        self.assertEqual(render([a, b]).count("[shared]"), 2)

    def test_reject_blank_or_unsafe_reason(self):
        for reason in ("", " ", " \u3000", "\u00a0"):
            self.reject([row(reason=reason)])
        for code in (*range(32), *range(127, 160), 0xAD, 0x200B, 0x2028, 0x2029, 0x202E,
                     0x2066, 0x2069, 0xFEFF, 0xD800, 0xDFFF):
            with self.subTest(code=code), self.assertRaises(ValueError) as failure:
                render([row(reason="不应回显" + chr(code) + "尾部")])
            self.assertNotIn("不应回显", str(failure.exception))

    def test_large_order_no_truncation(self):
        rows = [row(str(i), "unknown") for i in range(5000, 0, -1)]
        rows[-1]["reason"] = "核对" * 5000
        rows[-1]["signals"] = [str(i) for i in range(1000, -1, -1)]
        view = render(rows)
        self.assertIn("共 5000 项", view)
        self.assertEqual(view.count("] 依据不足\n"), 5000)
        self.assertTrue(view.endswith('"' + rows[-1]["reason"] + '"'))
        self.assertIn("信号  [0]、[1]、[10]、[100]、[1000]、[101]", view)
        self.assertLess(view.index("[5000] 依据不足"), view.index("[1] 依据不足"))


if __name__ == "__main__":
    unittest.main()
