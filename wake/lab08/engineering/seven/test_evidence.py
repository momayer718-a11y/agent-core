"""Regression checks on the frozen evidence and the optional job viewer."""

from collections import Counter
import csv
from pathlib import Path
import unittest

from habitspan import spans
from look import COLUMNS, records


ROOT = Path(__file__).resolve().parent


def rows(batch, key):
    with (ROOT / f"{batch}_{key}.csv").open(encoding="utf-8", newline="") as f:
        yield from csv.DictReader(f)


def trace(batch, i, methods, first=0, last=None, roles=("F",)):
    taken = records(batch, [i], methods.split(), first, last, roles)
    return [dict(zip(COLUMNS, r, strict=True)) for r in taken]


def one(batch, key, **where):
    result, = (r for r in rows(batch, key)
               if all(r[k] == str(v) for k, v in where.items()))
    return result


def act(a):
    return "".join(str(r["wait"]) for r in a)


class RecordedJobs(unittest.TestCase):
    def test_invalid_selection(self):
        for args in [("bad", [0], ["sum"]), ("turn", [], ["sum"]),
                     ("turn", [-1], ["sum"]), ("pilot", [0], ["link"]),
                     ("repeat", [0], ["echo"], 8, 6)]:
            with self.assertRaises(ValueError):
                list(records(*args))

    def test_first_collision_and_old_habit(self):
        early = trace("pilot", 0, "sum", 0, 11)
        self.assertEqual(act(early), "000011111111")
        self.assertEqual([r["elapsed"] for r in early], [2, 2, 2, 5] + [3] * 8)
        for role in ("P", "F"):
            now = trace("pilot", 0, "now", 4, 11, (role,))
            self.assertEqual([r["done"] - r["keep_done"] for r in now], [1] * 8)

    def test_two_singles_and_two_exits(self):
        for i, saved in [(100, 0), (124, 1)]:
            a = trace("turn", i, "sum")[-5:]
            self.assertEqual(act(a), "10101")
            check = spans([dict(id=str(j), base=1, actual=r["wait"]) for j, r in enumerate(a)])
            self.assertEqual([z["ids"] for z in check["runs"] if z["single"]], [["1"], ["3"]])
            for r in a[1::2]:
                self.assertEqual(r["keep_done"] - r["done"], 1)
                self.assertEqual(r["keep_exit"] - r["exit"], saved)

    def test_one_wait_record_can_change_a_decision(self):
        cases = {r["id"] for r in rows("turn", "cases") if r["target"] == "10101"}
        chosen = [r for r in rows("turn", "edits") if r["id"] in cases and r["pos"] == "1"]
        self.assertEqual(len(chosen), 480)
        hits = [r for r in chosen if r["wait"] == "0"]
        self.assertEqual(Counter(int(r["flips"], 16).bit_count() for r in hits), {1: 48, 2: 192})
        self.assertTrue(all(r["empty"] == r["swap"] == r["shift"] == "1" for r in hits))

    def test_identical_input_opposite_targets(self):
        for tag, a, b, method, cut in [("cross", 384, 416, "link", -3),
                                       ("repeat", 64, 32, "quiet", 14)]:
            u, v = [trace(tag, i, method) for i in (a, b)]
            def seen(z):
                return [(r["meters"], r["wait"], r["elapsed"]) for r in z[:cut]]
            self.assertEqual(seen(u), seen(v))
            self.assertEqual(u[cut]["meters"], v[cut]["meters"])
            self.assertEqual(u[cut]["wait"], v[cut]["wait"])
            self.assertNotEqual(u[cut]["reference_wait"], v[cut]["reference_wait"])

    def test_next_cart_reversal(self):
        cases = {r["id"]: r["lag"] for r in rows("cross", "cases")}
        calls = Counter()
        for r in rows("cross", "runs"):
            if r["rule"] in ("link", "prev"):
                calls[r["rule"], cases[r["id"]]] += int(r["strict"])
        self.assertEqual(calls, {("link", "1"): 64, ("link", "2"): 64,
                                 ("prev", "1"): 64, ("prev", "2"): 0})

    def test_lag_limit_and_witness(self):
        cases = {r["id"]: int(r["lag"]) for r in rows("repeat", "cases")}
        counts = Counter()
        for r in rows("repeat", "repair"):
            if r["rule"] == "echo":
                lag = cases[r["id"]]
                errors = int(r["mistakes"])
                self.assertLess(errors, lag)
                counts[lag, errors] += 1
        self.assertEqual([counts[n, n - 1] for n in range(1, 5)], [768, 252, 76, 16])
        jobs = trace("repeat", 197, "echo", 12)
        self.assertEqual([r["round"] for r in jobs if r["wait"] < r["reference_wait"]],
                         [16, 17, 18])

    def test_before_and_after_first_cost(self):
        for role in ("P", "F"):
            q, a = [trace("repeat", 609, rule, 0, 41, (role,)) for rule in ("quiet", "once")]
            self.assertEqual([r["done"] for r in q[:23]], [r["done"] for r in a[:23]])
            self.assertEqual(a[18]["done"] - a[18]["keep_done"], 1)
            self.assertEqual(sum(r["done"] - s["done"] for r, s in zip(q, a, strict=True)), 4)
            self.assertTrue(all(s[k] <= r[k] for r, s in zip(q, a, strict=True)
                                for k in ("done", "exit", "pickup")))

    def test_replacement_time_and_single_witnesses(self):
        r = one("repeat", "marks", id=609)
        self.assertEqual((r["first"], r["fork"], r["covered"]), ("18", "23", "23"))
        k = one("repeat", "cells", id=609, pos=1)
        self.assertEqual((k["group"], k["once"], k["target"]), ("1", "1", "1"))
        self.assertEqual(int(k["switches"], 16), sum(2**j for j in (23, 28, 33)))

    def test_same_cost_different_error(self):
        for rule, word in [("quiet", "01000"), ("once", "00001")]:
            a = trace("repeat", 760, rule, 12)
            self.assertEqual(act(a[-5:]), word)
            self.assertEqual(sum(r["wait"] < r["reference_wait"] for r in a), 6)
            self.assertEqual(sum(r["wait"] > r["reference_wait"] for r in a), 3)

    def test_full_and_partial_coverage(self):
        counts = Counter((bool(r["fork"]), bool(r["covered"]), bool(r["identical"]))
                         for r in rows("repeat", "marks") if r["first"])
        self.assertEqual(counts, {(True, True, True): 604, (True, True, False): 8,
                                  (True, False, False): 148, (False, True, True): 44,
                                  (False, False, False): 4})

    def test_which_actions_worsened(self):
        failures, helped, strong, days = [], 0, 0, set()
        for r in rows("repeat", "cells"):
            if r["quiet"] == r["once"]:
                continue
            if r["once"] != r["target"]:
                failures.append((int(r["id"]), int(r["pos"])))
            else:
                helped += 1
            if r["group"] == "1":
                self.assertEqual(r["once"], r["target"])
                self.assertGreaterEqual(int(r["switches"], 16).bit_count(), 3)
                strong += 1
                days.add(r["id"])
        self.assertEqual(failures, [(760, 1), (1016, 1), (2279, 1), (2535, 1)])
        self.assertEqual((helped, strong, len(days)), (1404, 1032, 552))

    def test_strict_and_end_only(self):
        items = {r["id"] for r in rows("repeat", "cases") if r["target"] == "10101"}
        self.assertEqual(len(items), 32)
        a = [r for r in rows("repeat", "runs") if r["id"] in items and r["rule"] == "echo"]
        self.assertEqual(Counter((r["fit"], r["harm"], r["strict"]) for r in a),
                         {("1", "1", "0"): 20, ("1", "0", "1"): 12})

    def test_stop_is_not_selective_reuse(self):
        for mode, fixed, good, clean in [("once", 548, 148, 64), ("older", 232, 20, 0),
                                         ("brake", 548, 0, 0)]:
            vals = [r for r in rows("repeat", "repair") if r["rule"] == mode and r["first"]]
            self.assertEqual(len(vals), 808)
            self.assertEqual([sum(int(r[k]) for r in vals)
                              for k in ["censored", "fixed", "joint", "clean"]],
                             [0, fixed, good, clean])

    def test_omit_after_actions(self):
        for batch, n in [("loop", 5760), ("repeat", 15360)]:
            a = list(rows(batch, "edits"))
            self.assertEqual(len(a), n)
            self.assertTrue(all(r["depth"] == r["omit_depth"] == r["mute_depth"]
                                and r["wait"] == r["omit"] == r["mute"] for r in a))


if __name__ == "__main__":
    unittest.main()
