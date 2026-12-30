"""Public trace API, uncertainty, and evidence boundaries."""

import copy
import json
import unittest

from corework.trace import describe, trace


def event(op, name, when, source=None, *, seen=None):
    row = dict(op=op, id=name, tick=when, seen=when if seen is None else seen)
    if source:
        row["source"] = source
    return row


def case(*rows, windows=None):
    w = {"A": [1, 2], "B": [1, 2]} if windows is None else windows
    return {"windows": w, "events": sorted(rows, key=lambda r: r["seen"])}


def closed(end, *rows, windows=None):
    data = case(*rows, windows=windows)
    data["events"] += [event("seal", "s" + k, end, k) for k in data["windows"]]
    data["events"].append(event("close", "done", end))
    return data


class TraceTests(unittest.TestCase):
    def test_empty_cannot_choose_even_the_only_name(self):
        for n in (0, 1, 2):
            view = trace(case(windows={"A": [0, 0]}), n)
            self.assertEqual(view["fixed"]["sources"], [])
            self.assertEqual(view["fixed"]["state"], "empty")
            self.assertIn("暂无取用", describe(view))
            self.assertFalse(view["causal_proof"] or view["execution_authorized"])
        self.assertTrue(view["advisory"])

    def test_exclusive_allocation_and_alternative_explanations(self):
        data = closed(
            5,
            event("take", "q", 1),
            event("take", "p", 2),
            event("release", "a", 2, "A"),
            event("release", "b", 3, "B"),
            event("release", "c", 3, "A"),
        )
        old = copy.deepcopy(data)
        view = trace(data, 6, focus="p")
        self.assertEqual(data, old)
        self.assertEqual(view, json.loads(json.dumps(view)))
        self.assertTrue(view["complete"])
        self.assertEqual(view["fixed"]["state"], "unique")
        self.assertEqual(view["fixed"]["sources"], ["A"])
        reason = view["fixed"]["rejected"]["B"]
        self.assertEqual((reason["required"], reason["available"]), (2, 1))
        self.assertEqual(reason["takes"], ["p", "q"])
        self.assertEqual(reason["by_source"], {"B": 1})
        other = view["mixed"]["alternatives"]
        self.assertEqual(set(other), {"A", "B"})
        for src, proof in other.items():
            self.assertEqual(proof["p"]["source"], src)
            self.assertNotEqual(proof["p"]["release"], proof["q"]["release"])
        self.assertIn("若 p 来自 B", describe(view))
        view["visible"]["releases"]["a"].append(8)
        self.assertEqual(data, old)

    def test_three_requests_require_three_distinct_returns(self):
        data = closed(
            3,
            *[event("take", x, 1) for x in "pqr"],
            event("release", "a", 2, "A"),
            event("release", "b", 3, "B"),
        )
        view = trace(data, 4, focus="p")
        self.assertEqual(view["fixed"]["state"], "conflict")
        mixed = view["mixed"]
        self.assertFalse(mixed["feasible"])
        self.assertEqual(mixed["alternatives"], {})
        self.assertEqual(mixed["items"]["p"]["sources"], [])
        self.assertEqual(
            mixed["shortage"],
            dict(takes=["p", "q", "r"], required=3, available=2, by_source={"A": 1, "B": 1}),
        )
        self.assertIn("3 次取用也只有 2", describe(view))

    def test_unreceived_and_future_slots_are_not_receipts(self):
        data = case(
            event("take", "future-0", 2),
            event("release", "future-1", 3, "A"),
            event("seal", "s", 3, "A"),
            event("close", "done", 4),
            windows={"A": [1, 1], "B": [1, 3], "C": [0, 0]},
        )
        view = trace(data, 5, focus="future-0")
        self.assertFalse(view["complete"])
        self.assertEqual(view["fixed"]["state"], "incomplete")
        self.assertEqual(
            view["open"], {"waiting": {"future-0": ["B"]}, "late": {"future-0": ["C"]}}
        )
        self.assertEqual(view["mixed"]["items"]["future-0"]["unseen"], ["B", "C"])
        for name, kind in [("A", "observed"), ("B", "waiting"), ("C", "late")]:
            record = view["mixed"]["alternatives"][name]["future-0"]
            self.assertEqual(
                record,
                dict(source=name, release="future-1" if name == "A" else None, basis=kind),
            )
        self.assertIn("期限已过", describe(view))

    def test_insufficient_marker_and_late_delivery(self):
        first = case(
            event("take", "p", 1),
            event("release", "a", 2, "A"),
            event("seal", "sa", 3, "A"),
            event("close", "done", 4),
        )
        late = case(
            *first["events"],
            event("release", "b", 2, "B", seen=5),
            event("seal", "sb", 4, "B", seen=5),
            event("close", "done2", 5),
        )
        v = trace(first, 5)
        self.assertEqual(v, trace(late, 5))
        self.assertEqual(v["fixed"]["state"], "incomplete")
        self.assertEqual(v["fixed"]["sources"], ["A", "B"])
        self.assertEqual(trace(late, 6)["fixed"]["state"], "multiple")
        self.assertEqual(trace(late, 7)["fixed"]["state"], "incomplete")

    def test_certain_impossibility_despite_missing_markers(self):
        a = case(
            event("take", "q", 1),
            event("take", "p", 4),
            event("seal", "left", 3, "A"),
            event("seal", "right", 3, "B"),
        )
        v = trace(a, 5)
        self.assertFalse(v["complete"])
        self.assertEqual(v["fixed"]["state"], "conflict")
        self.assertEqual(v["mixed"]["shortage"]["takes"], ["q"])

    def test_zero_delay_same_tick_and_distinct_flags(self):
        rows = closed(
            0, event("take", "x", 0), event("release", "y", 0, "A"), windows={"A": [0, 0]}
        )
        self.assertEqual(trace(rows, 1)["fixed"]["state"], "unique")
        rev = copy.deepcopy(rows)
        rev["events"].reverse()
        with self.assertRaises(ValueError):
            trace(rev, 1)
        self.assertEqual(trace(rows, 0)["fixed"]["state"], "empty")

    def test_reject_bad_inputs_before_filtering(self):
        rows = case(event("take", "q", 0))
        for bad in (True, -1, 2**63, 1.5, "1", None):
            with self.assertRaises(ValueError):
                trace(rows, bad)
        for w in (
            [],
            {},
            {"A": [0, True]},
            {"A": [3, 1]},
            {"A": [1, 2, 3]},
            {"": [1, 2]},
            {str(i): [0, 1] for i in range(17)},
        ):
            with self.assertRaises(ValueError):
                trace(case(windows=w), 1)
        for data in (
            {**rows, "extra": 4},
            case(event("release", "r", 10, "unknown")),
            case(event("take", "q", 10), event("close", "q", 11)),
            case(event("take", "q", 10, seen=5)),
            case(event("take", "q", 1, "A")),
            case(event("take", "q", 2**63 - 2)),
            case(*(event("take", f"t{i}", 0) for i in range(129))),
            case(*(event("release", f"r{i}", 0, "A") for i in range(513))),
        ):
            with self.assertRaises(ValueError):
                trace(data, 2**63 - 1)
        with self.assertRaises(ValueError):
            trace(case(event("release", "r", 10, "unknown")), 1)
        with self.assertRaises(ValueError):
            trace(rows, 1, focus="notHere")

    def test_largest_dense_observation(self):
        w = {f"s{i}": [0, 0] for i in range(16)}
        data = closed(
            0,
            *(event("take", f"q{i}", 0) for i in range(128)),
            *(event("release", f"r{i}", 0, f"s{i % 16}") for i in range(512)),
            windows=w,
        )
        v = trace(data, 1, focus="q0")
        self.assertEqual(v["fixed"]["state"], "conflict")
        self.assertTrue(v["mixed"]["feasible"])
        self.assertEqual(len(v["mixed"]["alternatives"]), 16)
        self.assertEqual(len(v["mixed"]["items"]["q0"]["releases"]), 512)
