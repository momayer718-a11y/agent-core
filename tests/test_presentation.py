"""Public contract tests. The only project import is the renderer under test."""

import copy
import json
import unittest

from corework.presentation import render


def row(key="a", state="todo", parents=(), title="整理材料", reason=""):
    return dict(id=key, state=state, depends=list(parents), title=title, reason=reason)


def summary(**updates):
    return dict(complete=False, next=[], hold=[], reusable=[], review=[]) | updates


class PresentationTests(unittest.TestCase):
    def test_fresh_plan(self):
        rows = [row("z"), row("a", parents=["z"]), row("A")]
        text = render(rows, summary(next=["z", "A"], hold=["a"]))
        self.assertIn("共 3 项", text)
        self.assertIn("可继续 2 项  待核验 0 项  暂缓 1 项  可复用 0 项", text)
        self.assertIn("下一步  [z] 按计划开始", text)
        self.assertIn("等待依赖  [z]", text)
        self.assertLess(text.index("  [z] 未开始"), text.index("  [A] 未开始"))
        self.assertNotIn("原因", text)
        self.assertFalse(text.endswith("\n"))

    def test_mixed_eight_items_and_risk(self):
        rows = [
            row("journal", "verified", title="保存计划"),
            row("receipt", "unknown", ["journal"], "核对回执", "是否收到尚未查清"),
            row("catalog", "blocked", title="登记能力", reason="材料未齐"),
            row("impact", "submitted", ["journal"], "复查依赖"),
            row("authority", "conflict", title="核对授权", reason="两份记录不同"),
            row("signals", "stale", ["journal"], "重算观察"),
            row("resume", parents=["receipt"], title="整理接手顺序"),
            row("terminal", title="输出中文"),
        ]
        groups = summary(next=["signals", "terminal"], review=["impact"],
                         hold=["receipt", "catalog", "authority", "resume"], reusable=["journal"])
        text = render(rows, groups)
        self.assertIn("共 8 项", text)
        self.assertIn("可继续 2 项  待核验 1 项  暂缓 4 项  可复用 1 项", text)
        self.assertIn("下一步  [impact] 独立核验已有产物，不重复提交", text)
        for label in ("禁止重试", "禁止覆盖", "等待权限或材料", "重新检查失效项"):
            self.assertIn(label, text)
        for item in rows:
            self.assertEqual(text.count('"' + item["title"] + '"'), 1)
            self.assertIn("（" + item["state"] + "）", text)
            if item["reason"]:
                self.assertEqual(text.count('原因  "' + item["reason"] + '"'), 1)

    def test_only_stops_and_no_automatic_retry(self):
        for state, expected in (("unknown", "禁止重试"), ("blocked", "等待权限"),
                                ("conflict", "禁止覆盖")):
            text = render([row(state=state)], summary(hold=["a"]))
            self.assertIn("下一步  [a]", text)
            self.assertIn(expected, text)
            self.assertNotIn("按计划开始", text)
        rows = [row("b", "blocked"), row("c", "conflict"), row("u", "unknown")]
        text = render(rows, summary(hold=["b", "c", "u"]))
        self.assertIn("下一步  [u]", text)
        self.assertIn("禁止覆盖", text)

    def test_verified_child_of_unverified_parent(self):
        rows = [row("out", "submitted", ["mid", "aux"]), row("mid", "verified", ["root"]),
                row("root", "unknown"), row("aux", "verified")]
        valid = summary(hold=["out", "mid", "root"], reusable=["aux"])
        text = render(rows, valid)
        self.assertIn("下一步  [root]", text)
        self.assertIn("暂不复用此结果", text)
        self.assertNotIn("独立核验已有产物", text)
        self.assertNotIn("等待依赖  [aux]", text)
        self.assertIn("等待依赖  [mid]", text)
        forged = summary(hold=["root"], reusable=["mid", "aux"], review=["out"])
        with self.assertRaises(ValueError):
            render(rows, forged)

    def test_fresh_snapshot_after_revocation(self):
        original = [row("deliver", "verified", ["check"]), row("check", "verified")]
        done = summary(complete=True, reusable=["deliver", "check"])
        before = render(original, done)
        self.assertIn("已全部核验", before)
        self.assertIn("无需重复交付", before)
        changed = [original[0], row("check", "stale")]
        with self.assertRaises(ValueError):
            render(changed, done)
        after = render(changed, summary(hold=["deliver"], next=["check"]))
        self.assertIn("下一步  [check] 重新检查失效项", after)
        self.assertNotIn("已全部核验", after)
        self.assertEqual(render(original, done), before)

    def test_valid_unicode_quoting_and_no_truncation(self):
        title = '核验 "收件" \\ 甲\u3000乙 e\u0301 🌱'
        reason = '【可继续】 [x] "假提示" ' + "说明" * 1024
        text = render([row(title=title, reason=reason)], summary(next=["a"]))
        self.assertIn(json.dumps(title, ensure_ascii=False), text)
        self.assertIn(json.dumps(reason, ensure_ascii=False), text)
        self.assertEqual(sum(t.startswith("【") for t in text.splitlines()), 1)
        self.assertNotIn("\x1b", text)

    def test_no_mutation_or_dependence_on_mapping_order(self):
        rows = [row("x", "unknown"), row("y", "stale", ["x"])]
        groups = summary(hold=["x", "y"])
        copy_before = copy.deepcopy([rows, groups])
        out = render(rows, groups)
        self.assertEqual([rows, groups], copy_before)
        self.assertEqual(out, render([dict(reversed(r.items())) for r in rows],
                                      dict(reversed(groups.items()))))
        bad = summary(next=["x", "y"])
        saved = copy.deepcopy([rows, bad])
        with self.assertRaises(ValueError):
            render(rows, bad)
        self.assertEqual([rows, bad], saved)

    def test_id_boundaries(self):
        for key in ("0", "x.Y_Z-2", "z" * 64):
            self.assertIn(f"[{key}]", render([row(key)], summary(next=[key])))
        for key in ("", "z" * 65, "中", ".bad", "_x", "-x", "x y", "é", "a\n", "１",
                    "a/b", "a:b", "a*", "K", True, None, 17, {}, []):
            with self.subTest(key=key), self.assertRaises(ValueError):
                render([row(key)], summary(next=[key]))

    def test_control_and_directional_characters(self):
        codes = [*range(32), *range(127, 160), 0xAD, 0x200B, 0x2028, 0x2029, 0x202E,
                 0x2066, 0x2069, 0xFEFF, 0xD800, 0xDFFF]
        for code in codes:
            for field in ("title", "reason"):
                value = "外来正文" + chr(code) + "尾部"
                with self.subTest(code=code, field=field), self.assertRaises(ValueError) as trap:
                    render([row(**{field: value})], summary(next=["a"]))
                self.assertNotIn("外来正文", str(trap.exception))
        for seq in ("\x1b[2J", "\x1b]8;;link\x07", "\r下一步", "\n【可继续】", "\x9b31m"):
            with self.assertRaises(ValueError):
                render([row(reason=seq)], summary(next=["a"]))

    def test_invalid_rows(self):
        valid = summary(next=["a"])
        for bad in (None, False, {}, [], [None], [True], [0], [row(), row()], (row(),),
                    [row() | {"extra": 1}], [row(title="")], [row(title=" \u3000 ")]):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                render(bad, valid)
        for field in row():
            missing = row()
            del missing[field]
            with self.assertRaises(ValueError):
                render([missing], valid)
            for v in ([], {}, 1, True, None):
                if field == "depends" and v == []:
                    continue
                with self.subTest(field=field, value=v), self.assertRaises(ValueError):
                    render([row() | {field: v}], valid)
        for bad in ("ready", "TODO", "", "unknown\n"):
            with self.assertRaises(ValueError):
                render([row(state=bad)], summary(hold=["a"]))

    def test_dependencies_and_cycle_detection(self):
        for deps in (["a"], ["absent"], ["b", "b"], "b", [[]], [{}], [False], ["b\n"], ("b",)):
            with self.subTest(deps=deps), self.assertRaises(ValueError):
                render([row("a", "blocked") | {"depends": deps}, row("b", "blocked")],
                       summary(hold=["a", "b"]))
        with self.assertRaises(ValueError):
            render([row("a", "unknown", ["b"]), row("b", "verified", ["a"]), row("z")],
                   summary(hold=["a", "b"], next=["z"]))

    def test_strict_summary(self):
        valid = summary(next=["a", "b"], hold=["x"])
        rows = [row("a"), row("b"), row("x", "unknown")]
        for bad in (False, None, [], {}, valid | {"surplus": 1}, valid | {"next": ["b", "a"]},
                    valid | {"next": ["a"]}, valid | {"next": ["a", "b", "b"]},
                    valid | {"review": ["x"]}, valid | {"hold": ["missing"]},
                    valid | {"hold": ["a"], "next": ["x", "b"]}):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                render(rows, bad)
        for field in valid:
            missing = dict(valid)
            del missing[field]
            with self.assertRaises(ValueError):
                render(rows, missing)
            for bad in (0, 1, {}, None, "a", "false", (), [None], [{}], [[]]):
                with self.subTest(field=field, bad=bad), self.assertRaises(ValueError):
                    render(rows, valid | {field: bad})
        with self.assertRaises(ValueError):
            render([row(state="verified")], summary(complete=1, reusable=["a"]))

    def test_long_reverse_chain(self):
        keys = [f"t{i}" for i in range(5000)]
        rows = [row(key, "verified", [keys[i+1]] if i+1 < len(keys) else [])
                for i, key in enumerate(keys)]
        text = render(rows, summary(complete=True, reusable=keys))
        self.assertIn("可复用 5000 项", text)
        rows[-1]["state"] = "unknown"
        text = render(rows, summary(hold=keys))
        self.assertIn("暂缓 5000 项", text)
        self.assertIn("下一步  [t4999]", text)
        self.assertEqual(text.count("等待依赖"), 4999)


if __name__ == "__main__":
    unittest.main()
