"""Tests of the independent bounds, lineage and negative results."""

import itertools
import unittest
from random import Random

from rehearsal.intake import STATIONS

from . import (
    counterfactual,
    coverage,
    evidence,
    forecast,
    lineage,
    oracle,
    orders,
    workshop,
)
from .record import load
from .replay import document


class ProtocolTests(unittest.TestCase):
    def test_inventory_and_reuse(self):
        traces = lineage.report()["runs"]
        self.assertEqual(traces["stage2"]["invocations"][0]["path"], "m4_schedule.py")
        self.assertTrue(traces["stage2"]["invocations"][0]["previous_bytes"])
        self.assertEqual(traces["renamed5"]["changed_or_missing"], [])
        self.assertEqual(
            traces["renamed5"]["view_files"],
            {"H2": ["bcwdr7_oak_bay_fir.json"], "L6": ["bcwdr7_ash_elm.json"]},
        )
        for name in ("stage4", "stage5", "stage7", "stage9", "stage13"):
            self.assertTrue(all(traces[name]["view_files"].values()))
        self.assertEqual(traces["changed6"]["viewed_before_first_accept"], ["J9"])
        self.assertEqual(traces["repeat6"]["viewed_before_first_accept"], ["J9", "U4"])

    def test_same_assignment_both_with_and_without_inheritance(self):
        for i in (2, 3, 5):
            left, right = load(f"stage{i}"), load(f"blank{i}")
            self.assertEqual(document(left), document(right))
            self.assertEqual(left["plan"], right["plan"])
            self.assertEqual(left["editions"], right["editions"])
        self.assertFalse(load("blank3")["files"])

    def test_objective_changed_and_then_expired(self):
        normal, all_sites = load("stage10"), load("kept10")
        d = document(normal)
        self.assertEqual(d, document(all_sites))
        self.assertFalse(coverage.covers(d, normal["plan"]))
        self.assertTrue(coverage.covers(d, all_sites["plan"]))
        self.assertEqual((oracle.best(d)[0], coverage.fair(d)[0]), (195, 170))
        self.assertEqual(lineage.inherited("stage10"), lineage.inherited("kept10"))

    def test_conditioned_upper_bound_is_attainable(self):
        delayed = load("changed6")
        r = document(delayed)
        plan = next(data for _, cmd, data, _ in delayed["actions"] if cmd == "post")
        locked = counterfactual.response(r, delayed["seats"]["J9"], plan)
        self.assertEqual(oracle.evaluate(r, delayed["plan"]), locked)
        self.assertEqual((locked, oracle.best(r)[0]), (211, 286))
        self.assertEqual(document(load("repeat6")), r)

    def test_roster_and_source_are_different_checks(self):
        report = evidence.report()
        self.assertEqual(
            report["stale5"]["before"], {"roster": "match", "receipt": "different"}
        )
        self.assertEqual(report["register14"]["before"]["roster"], "different")
        for result in report.values():
            self.assertEqual(result["after"]["receipt"], "match")
        self.assertEqual(
            evidence.compare(load("stage5"), "H2", None)["receipt"], "missing"
        )

    def test_actual_successor_checks_truncated_input_backwards(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory

        with TemporaryDirectory() as tmp:
            self.assertEqual(
                workshop.successor(Path(tmp)),
                {"incomplete_accepted": True, "complete_rejected": True},
            )
        self.assertEqual(load("short15")["plan"], load("stage15")["plan"])
        self.assertEqual(load("memory15")["plan"], load("stage15")["plan"])

    def test_forecast_visible_data_and_population(self):
        d = document(load("missing11"))
        real = forecast.materials()
        self.assertNotIn(forecast.OTHER, real)
        self.assertEqual(
            real[forecast.MINE], forecast.materials(local_only=True)[forecast.MINE]
        )
        for seed in (60000, 60255):
            for change in (False, True):
                other = forecast.hidden_orders(d, seed, pressure=change)
                self.assertEqual(
                    orders.seat(other, forecast.DESK), orders.seat(d, forecast.DESK)
                )
                self.assertNotEqual(d, other)


class BoundsTests(unittest.TestCase):
    def test_coverage_against_full_enumeration(self):
        rng = Random(918)
        for i in range(45):
            items = {
                str(k): {
                    "site": site,
                    "modes": {
                        m: {
                            "points": rng.randint(-5, 12),
                            "use": {"x": rng.randrange(3)},
                        }
                        for m in "AB"
                    },
                }
                for k, site in enumerate((*STATIONS, "bay"))
            }
            links = [("0", "3", -9), ("2", "5", 14)] if i % 2 else []
            d = {"stock": {"x": rng.randint(1, 10)}, "orders": items, "links": links}
            best = None
            for choices in itertools.product((None, "A", "B"), repeat=len(items)):
                p = {k: v for k, v in zip(items, choices, strict=True) if v}
                if {items[k]["site"] for k in p} != set(STATIONS):
                    continue
                try:
                    score = orders.total(d, p)[0]
                except ValueError:
                    continue
                if best is None or score > best:
                    best = score
            fair = coverage.fair(d)
            self.assertEqual(None if fair is None else fair[0], best)

    def test_pair_only_algorithm_fails_closed_on_shared_endpoint(self):
        with self.assertRaisesRegex(ValueError, "disjoint"):
            coverage.fair(document(load("stage13")))
        with self.assertRaisesRegex(ValueError, "three pairs"):
            orders.build(2, 4, {}, linked=True, overlap=True)

    def test_skip_negative_choices_across_local_ties(self):
        rows = {
            k: {"site": "fir", "modes": {"A": {"points": p, "use": {"x": 1}}}}
            for k, p in zip("abc", (5, 5, -99), strict=True)
        }
        d = {"stock": {"x": 1}, "orders": rows, "links": []}
        self.assertCountEqual(
            counterfactual.completions(d, ["fir"]), [{"a": "A"}, {"b": "A"}]
        )


if __name__ == "__main__":
    unittest.main()
