"""Contract checks for the standalone recovery renderer."""

from copy import deepcopy
from itertools import permutations
import json
import unittest

from corework.briefing import render_recovery


def item(key="a", state="todo", **changes):
    data = dict(id=key, title="处理样件", state=state, reason="", missing={},
                roots=[] if state == "verified" else [key])
    return data | changes


class BriefingTests(unittest.TestCase):
    def test_local_gap_and_independent_work(self):
        rows = [item("publish", roots=["receipt"]), item("other"),
                item("receipt", "unknown", missing={"south": [[2, 4], [9, 9]], "A": [[1, 1]]},
                     reason="未收到末段")]
        text = render_recovery(rows)
        self.assertIn("1 项缺页 · 1 项等待上游", text)
        self.assertIn("下一步  [receipt] 先只读查找来源 [A] 第 1 条", text)
        self.assertIn("可继续  [other]\n", text)
        self.assertIn("等待上游  [receipt]", text)
        self.assertIn("来源 [south] 第 2-4 条、第 9 条", text)
        self.assertIn("同一交付、同一版本核对", text)
        self.assertIn('原因  "未收到末段"', text)
        self.assertIn("禁止重发", text)

    def test_waiting_gap_does_not_jump_a_permission_hold(self):
        child = item("delta", "unknown", roots=["base"], missing={"s": [[2, 2]]})
        root = item("base", "blocked", reason="缺申请材料")
        for order in ([child, root], [root, child]):
            text = render_recovery(order)
            self.assertIn("下一步  [base] 等待权限", text)
            self.assertNotIn("先只读查找", text)
            self.assertIn("来源 [s] 第 2 条", text)
            self.assertIn("先等上游核验，保留原记录，禁止重发", text)
            self.assertIn("下一步  [open] 按计划开始", render_recovery(order + [item("open")]))

    def test_priority_order_and_stable_render(self):
        rows = [item("z"), item("x", "stale"), item("b", "submitted"), item("a", "unknown"),
                item("c", "conflict", reason="同一交付出现两个效果")]
        for order in permutations(rows):
            sample = list(order)
            before = deepcopy(sample)
            text = render_recovery(sample)
            self.assertIn("下一步  [c] 保留原记录", text)
            self.assertIn("可继续  [x]、[z]", text)
            self.assertIn("禁止覆盖或重发", text)
            self.assertEqual(sample, before)
            self.assertEqual(text, render_recovery(sample))
            details = [line.split("]")[0][1:] for line in text.splitlines() if line.startswith("[")]
            self.assertEqual(details, [r["id"] for r in sample])
        self.assertIn("下一步  [z]", render_recovery([item("z"), item("a")]))

    def test_self_and_upstream_roots(self):
        rows = [item("job", roots=["z", "job", "x"]), item("x", "unknown"), item("z", "stale")]
        first = render_recovery(rows)
        self.assertIn("等待上游  [x]、[z]", first)
        self.assertIn("本项也有未解除的阻塞", first)
        self.assertIn("可继续  [z]\n", first)
        self.assertNotIn("等待上游  [job]", first)
        rows[0]["roots"].reverse()
        self.assertEqual(first, render_recovery(rows))

    def test_ambiguous_projection_never_claims_complete(self):
        text = render_recovery([item("a", roots=["b"]), item("b", roots=["a"])])
        self.assertIn("核对根阻塞清单", text)
        self.assertNotIn("全部已核验", text)
        text = render_recovery([item("ok", "verified", missing={"X": [[3, 3]]})])
        self.assertIn("暂不复用", text)
        self.assertNotIn("全部已核验", text)

    def test_normal_transitions_replay_and_new_version(self):
        for state, phrase in (("todo", "按计划开始"), ("stale", "重查失效"),
                              ("submitted", "独立核验已有产物"), ("unknown", "只读核对原操作"),
                              ("blocked", "等待权限或材料"), ("conflict", "禁止覆盖或重发"),
                              ("verified", "全部已核验")):
            screen = render_recovery([item(state=state)])
            self.assertIn(phrase, screen.splitlines()[1])
            self.assertIn(f"（{state}）", screen)
            if state in {"unknown", "conflict"}:
                self.assertIn("禁止重发", screen)
                self.assertNotIn("按计划开始", screen)
        earlier = [item(state="unknown", missing={"x": [[4, 4]]})]
        later = [item(state="verified")]
        old = render_recovery(earlier)
        current = render_recovery(later)
        self.assertNotIn("缺页  来源", current)
        self.assertEqual(old, render_recovery(earlier))
        self.assertIn("重查失效", render_recovery([item(state="stale", reason="版本更新")]))
        self.assertEqual(current, render_recovery(later))

    def test_sorting_sources_and_quoting_data(self):
        row = item("a", "unknown", missing={"z": [[2, 3]], "Z": [[5, 5]]},
                   title='复核 "编号" \\ 🚋', reason="等待上游  [x]  " + "备" * 2000)
        text = render_recovery([row])
        self.assertLess(text.index("缺页  来源 [Z]"), text.index("缺页  来源 [z]"))
        self.assertIn(json.dumps(row["title"], ensure_ascii=False), text)
        self.assertIn(json.dumps(row["reason"], ensure_ascii=False), text)
        row["missing"] = dict(reversed(row["missing"].items()))
        self.assertEqual(text, render_recovery([dict(reversed(row.items()))]))
        self.assertNotIn("原因  ", render_recovery([item()]))

    def test_no_range_expansion(self):
        text = render_recovery([item(missing={"q": [[1, 2**63-1]]})])
        self.assertIn("第 1-9223372036854775807 条", text)
        self.assertLess(len(text), 500)
        value = 10**5000
        text = render_recovery([item(missing={"q": [[value, value]]})])
        self.assertIn("第 1" + "0"*5000 + " 条", text)

    def test_reject_bad_intervals(self):
        for bad in (None, (), [], {}, "1-2", [1], [(1, 2)], [[1]], [[1, 2, 3]], [[3, 2]],
                    [[0, 1]], [[-2, -1]], [[True, 2]], [[1, False]], [[1, 2.0]], [["1", 2]],
                    [[1, []]], [[1, 2], [1, 2]], [[1, 3], [2, 5]], [[1, 3], [4, 5]],
                    [[1, 2], [2, 3]], [[4, 5], [1, 2]], [[1, 1], [4, 5], [6, 8]]):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                render_recovery([item(missing={"src": bad})])

    def test_bad_shapes_and_states(self):
        for bad in (None, {}, "x", True, [], (item(),), [0], [None], [item(), item()],
                    [item(extra=0)], [item(title="")], [item(title=" \u3000")]):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                render_recovery(bad)
        for field in item():
            partial = item()
            del partial[field]
            with self.assertRaises(ValueError):
                render_recovery([partial])
            for val in (None, False, 0, 11, [], {}):
                if field == "missing" and val == {}:
                    continue
                with self.subTest(field=field, val=val), self.assertRaises(ValueError):
                    render_recovery([item() | {field: val}])
        for state in ("ready", "Verified", "", "todo\n"):
            with self.assertRaises(ValueError):
                render_recovery([item(state=state)])

    def test_roots_are_exact_and_known(self):
        for bad in ("a", ["x"], ["a", "a"], [1], [[]], [False], [], ("a",)):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                render_recovery([item(roots=bad)])
        with self.assertRaises(ValueError):
            render_recovery([item(state="verified", roots=["a"])])
        for state in ("todo", "unknown", "conflict", "blocked", "stale", "submitted"):
            with self.assertRaises(ValueError):
                render_recovery([item(state=state, roots=[])])

    def test_ids_and_no_mutation_on_error(self):
        for name in ("X", "0.a-_9", "X"*64):
            self.assertIn(f"[{name}]", render_recovery([item(name, missing={name: [[1, 1]]})]))
        for name in ("", "-", ".x", "_a", "a\n", "x/y", "本", "０", "X"*65, "a b", None, False, 7):
            for bad in (item(name), item(roots=[name]), item(missing={name: [[1, 1]]})):
                before = deepcopy(bad)
                with self.assertRaises(ValueError):
                    render_recovery([bad])
                self.assertEqual(before, bad)

    def test_no_unsafe_control_or_multiline(self):
        for code in (*range(32), *range(127, 160), 0x200B, 0x2028, 0x2029, 0x202E,
                     0x2066, 0x2069, 0xFEFF, 0xD800, 0xDFFF):
            for field in ("title", "reason"):
                with self.subTest(code=code, field=field), self.assertRaises(ValueError) as caught:
                    render_recovery([item(**{field: "外来内容" + chr(code) + "尾部"})])
                self.assertNotIn("外来内容", str(caught.exception))

    def test_long_plan_nontopological(self):
        rows = [item(f"task{i}", roots=["root"]) for i in range(5000)]
        rows.append(item("root", "submitted"))
        screen = render_recovery(rows)
        self.assertEqual(screen.count("等待上游  [root]"), 5000)
        self.assertIn("下一步  [root] 独立核验已有产物", screen)


if __name__ == "__main__":
    unittest.main()
