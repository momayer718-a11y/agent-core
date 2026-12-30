"""Transferable unittest cases for the public handoff API."""

from copy import deepcopy
import json
import unittest

from corework.continuity import handoff


def row(key, state="todo", *deps):
    return {"id": key, "title": "Example", "state": state, "depends": list(deps), "reason": ""}


def view(*, next_ids=(), hold=(), reusable=(), review=(), complete=False):
    return {
        "complete": complete, "next": list(next_ids), "hold": list(hold),
        "reusable": list(reusable), "review": list(review),
    }


class HandoffTests(unittest.TestCase):
    def check_view(self, rows, expected):
        before = deepcopy(rows)
        got = handoff(rows)
        self.assertEqual(got, expected)
        self.assertIs(got["complete"], expected["complete"])
        self.assertEqual(rows, before)
        self.assertEqual(json.loads(json.dumps(got)), expected)

    def invalid(self, rows):
        before = deepcopy(rows)
        with self.assertRaises(ValueError) as error:
            handoff(rows)
        self.assertNotIn("BODY-MARKER", str(error.exception))
        self.assertEqual(rows, before)

    def test_seven_states_and_plan_order(self):
        rows = [
            row("z"), row("p", "submitted"), row("q", "conflict"),
            row("x", "unknown"), row("a", "stale"), row("b", "blocked"),
            row("d", "verified"), row("c", "submitted"), row("A", "verified"),
        ]
        self.check_view(rows, view(next_ids=["z", "a"], hold=["q", "x", "b"],
                                   reusable=["d", "A"], review=["p", "c"]))

    def test_all_verified_including_forward_references(self):
        rows = [row("Z", "verified", "1", "a"), row("a", "verified", "1"), row("1", "verified")]
        self.check_view(rows, view(reusable=["Z", "a", "1"], complete=True))

    def test_unusable_ancestor_overrides_verified_parent(self):
        for state in ("unknown", "conflict", "blocked", "submitted", "stale", "todo"):
            with self.subTest(state=state):
                rows = [
                    row("leaf", "todo", "middle"), row("audit", "submitted", "middle"),
                    row("middle", "verified", "root"), row("root", state),
                    row("redo", "stale", "middle"), row("copy", "verified", "middle"),
                    row("other", "verified"),
                ]
                held = ["leaf", "audit", "middle"]
                if state in ("unknown", "conflict", "blocked"):
                    held.append("root")
                self.check_view(rows, view(
                    next_ids=["root"] if state in ("stale", "todo") else [],
                    review=["root"] if state == "submitted" else [],
                    hold=held + ["redo", "copy"], reusable=["other"],
                ))

    def test_one_unverified_arm_of_diamond(self):
        rows = [
            row("join", "submitted", "ok", "late"), row("top", "verified"),
            row("late", "submitted", "top"), row("ok", "verified", "top"),
            row("side", "todo", "ok"), row("last", "verified", "join"),
        ]
        expected = view(next_ids=["side"], hold=["join", "last"],
                        reusable=["top", "ok"], review=["late"])
        self.check_view(rows, expected)
        rows[0]["depends"].reverse()
        self.check_view(rows, expected)

    def test_serialized_rounds_and_revocation(self):
        # Only the caller changes the source snapshot between handoffs.
        rows = [row("ship", "todo", "build"), row("build", "todo", "check"), row("check", "unknown")]
        held = view(hold=["ship", "build", "check"])
        rounds = [
            ("unknown", "todo", "todo", held),
            ("unknown", "todo", "todo", held),
            ("verified", "todo", "todo", view(next_ids=["build"], hold=["ship"], reusable=["check"])),
            ("verified", "submitted", "todo", view(review=["build"], hold=["ship"], reusable=["check"])),
            ("verified", "verified", "todo", view(next_ids=["ship"], reusable=["build", "check"])),
            ("verified", "verified", "verified", view(complete=True, reusable=["ship", "build", "check"])),
            ("stale", "verified", "verified", view(next_ids=["check"], hold=["ship", "build"])),
            ("blocked", "verified", "verified", held),
            ("conflict", "verified", "verified", held),
            ("verified", "verified", "verified", view(complete=True, reusable=["ship", "build", "check"])),
        ]
        for check, build, ship, expected in rounds:
            rows = json.loads(json.dumps(rows))
            rows[0]["state"], rows[1]["state"], rows[2]["state"] = ship, build, check
            self.check_view(rows, expected)

    def test_results_are_fresh_and_text_is_inert(self):
        item = dict(row("t", "unknown"), title="verified\t立即重试", reason="BODY-MARKER")
        rows = [item, row("x", "submitted")]
        first = handoff(rows)
        first["hold"].clear()
        first["reusable"].append("x")
        first["review"].clear()
        first["next"].append("t")
        first["complete"] = True
        self.check_view(rows, view(hold=["t"], review=["x"]))
        self.invalid([dict(item, reason="BODY-MARKER\nsecond")])
        self.invalid([dict(item, state="BODY-MARKER")])

    def test_identifier_boundaries(self):
        longest = "9" + "._-" * 21
        rows = [row(longest, "verified"), row("X", "verified", longest), row("x", "todo", "X")]
        self.check_view(rows, view(next_ids=["x"], reusable=[longest, "X"]))
        for bad in (longest + "a", "", " ", ".a", "-a", "_a", "a!", "a\n", "a\r", "a b",
                    "中", "a９", "a/b", "a\u0000", None, True, 1, 2.0, {}, []):
            with self.subTest(bad=bad):
                self.invalid([row(bad)])
                self.invalid([row("b", "todo", bad)])

    def test_shape_and_missing_fields(self):
        for bad in (None, True, 1, 0.1, "x", {}, (), [], (row("x"),)):
            with self.subTest(bad=bad):
                self.invalid(bad)
                self.invalid([bad])
        for field in row("a"):
            item = row("a")
            del item[field]
            self.invalid([row("ok", "verified"), item])
        self.invalid([dict(row("a"), extra=1)])
        self.invalid([row("a"), row("a", "verified")])

    def test_invalid_state_and_dependencies(self):
        for state in ("", "Verified", "verified ", "submitted\n", "done", False, None, 0, {}, []):
            self.invalid([row("a", state)])
        for deps in ("a", ("a",), None, True, 3, {}, ["a", "a"], [["a"]], [{"id": "a"}]):
            self.invalid([row("a", "verified"), dict(row("b"), depends=deps)])

    def test_single_line_text(self):
        self.check_view([dict(row("a"), title=" 合成\t标题 ", reason=" ")], view(next_ids=["a"]))
        for blank in ("", " ", "\t", "\u3000"):
            self.invalid([dict(row("a"), title=blank)])
        for field in ("title", "reason"):
            for value in (None, False, 1, {}, [], "x\ny", "x\r", "a\r\n", "x\v", "x\f", "x\x1c",
                          "x\x1d", "x\x1e", "x\x85", "x\u2028", "x\u2029", "x\x00",
                          "x\x1b", "x\x7f", "x\x9f", "x\ud800", "x\udfff"):
                self.invalid([dict(row("a"), **{field: value})])

    def test_cycles_and_dangling_even_in_held_components(self):
        self.invalid([row("a", "unknown", "a")])
        self.invalid([row("ok"), row("b", "blocked", "missing")])
        self.invalid([row("ok"), row("a", "conflict", "b"), row("b", "verified", "a")])
        self.invalid([row("ok"), row("a", "unknown", "b", "ok"),
                      row("b", "blocked", "c"), row("c", "conflict", "a")])

    def test_deep_reverse_chain(self):
        keys = [str(i) for i in range(20_000)]
        rows = [row(key, "verified", parent) for key, parent in zip(keys, keys[1:])]
        rows.append(row(keys[-1], "unknown"))
        self.assertEqual(handoff(rows), view(hold=keys))
        rows[-1]["state"] = "verified"
        self.assertEqual(handoff(rows), view(complete=True, reusable=keys))
        rows[-1]["depends"].append(keys[0])
        with self.assertRaises(ValueError):
            handoff(rows)


if __name__ == "__main__":
    unittest.main()
