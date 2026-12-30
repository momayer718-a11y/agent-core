"""Public contract tests for catalog.discover, with no research dependencies."""

import copy
import itertools
import json
import unittest

from corework.catalog import discover


def entry(version, *parents, name="send", active=True, tested=True):
    return {"id": version, "capability": name, "requires": list(parents),
            "active": active, "tested": tested}


class DiscoveryTests(unittest.TestCase):
    def test_empty_and_unknown(self):
        self.assertEqual(discover([], "send"), [])
        self.assertEqual(discover([entry("a")], "SEND"), [])

    def test_literal_capability_and_order(self):
        ids = ["v2", "0", "v10", "V", "a-._", "a" * 64]
        rows = [entry(i, name="Queue-3.0") for i in ids]
        rows += [entry("other", name="queue-3.0"), entry("Queue-3.0")]
        self.assertEqual(discover(rows, "Queue-3.0"), sorted(ids))
        self.assertEqual(discover(rows, "queue-3.0"), ["other"])
        self.assertEqual(discover(rows, "send"), ["Queue-3.0"])

    def test_cross_capability_permutations_and_diamond(self):
        rows = [entry("root", name="read"), entry("x", "root", name="pack"),
                entry("y", "root", name="sign"), entry("tip", "x", "y")]
        for order in itertools.permutations(rows):
            self.assertEqual(discover(list(order), "send"), ["tip"])
        rows[2]["tested"] = False
        self.assertEqual(discover(rows, "send"), [])
        self.assertEqual(discover(rows, "pack"), ["x"])

    def test_repeated_reference_is_one_requirement(self):
        rows = [entry("a", "p", "p", "p"), entry("p", name="prepare")]
        self.assertEqual(discover(rows, "send"), ["a"])
        rows[1]["active"] = False
        self.assertEqual(discover(rows, "send"), [])

    def test_all_flag_combinations_at_any_depth(self):
        for pos, a, t in itertools.product(range(3), (True, False), (True, False)):
            rows = [entry("a"), entry("b", "a"), entry("c", "b")]
            rows[pos].update(active=a, tested=t)
            expected = ["a", "b", "c"] if a and t else ["a", "b", "c"][:pos]
            self.assertEqual(discover(rows, "send"), expected, (pos, a, t))

    def test_missing_cycle_and_dependents_do_not_poison_other_roots(self):
        rows = [entry("a", "a"), entry("b", "c"), entry("c", "b", "ok"),
                entry("fromC", "c"), entry("fromA", "a"), entry("e", "lost"),
                entry("mixed", "ok", "e"), entry("ok"), entry("good", "ok")]
        self.assertEqual(discover(rows, "send"), ["good", "ok"])

    def test_removal_same_name_and_explicit_new_version(self):
        rows = [entry("ship.1", "wrap.1"), entry("wrap.1", "read.1", name="wrap"),
                entry("read.1", name="read"), entry("read.2", name="read")]
        self.assertEqual(discover(rows, "send"), ["ship.1"])
        rows[2]["active"] = False
        self.assertEqual(discover(rows, "read"), ["read.2"])
        self.assertEqual(discover(rows, "send"), [])
        del rows[2]
        self.assertEqual(discover(rows, "send"), [])
        rows += [entry("wrap.2", "read.2", name="wrap"),
                 entry("ship.2", "wrap.2", tested=False)]
        self.assertEqual(discover(rows, "send"), [])
        rows[-1]["tested"] = True
        self.assertEqual(discover(rows, "send"), ["ship.2"])

    def test_inputs_and_results_are_independent(self):
        rows = [entry("b", "a"), entry("a")]
        before = copy.deepcopy(rows)
        found = discover(rows, "send")
        self.assertIs(type(found), list)
        found.clear()
        self.assertEqual(rows, before)
        self.assertEqual(discover(json.loads(json.dumps(rows)), "send"), ["a", "b"])
        self.assertEqual(discover(rows, "send"), ["a", "b"])
        self.assertEqual(rows, before)

    def test_long_chain_cycle_and_revoked_root(self):
        size = 12000
        rows = [entry(str(i), str(i - 1), name="middle") for i in range(size, 0, -1)]
        rows[0]["capability"] = "send"
        rows.append(entry("0", name="source"))
        self.assertEqual(discover(rows, "send"), [str(size)])
        rows[-1]["active"] = False
        self.assertEqual(discover(rows, "send"), [])
        rows[-1] = entry("0", str(size - 1), name="source")
        rows.append(entry("free"))
        self.assertEqual(discover(rows, "send"), ["free"])


class InvalidCatalogTests(unittest.TestCase):
    def test_non_lists_and_wrong_records(self):
        for value in [None, False, {}, 1, 1.0, "a", (), (entry("x"),),
                      [None], [[]], [1], ["a"], [{}]]:
            with self.subTest(value=value), self.assertRaises(ValueError):
                discover(value, "send")

    def test_exact_fields_even_if_inactive_or_unrelated(self):
        valid = entry("x", name="unused", active=False)
        for key in valid:
            bad = dict(valid)
            del bad[key]
            with self.subTest(key=key), self.assertRaises(ValueError):
                discover([entry("ok"), bad], "send")
        with self.assertRaises(ValueError):
            discover([dict(valid, extra=1)], "send")
        with self.assertRaises(ValueError):
            discover([dict(valid, requires=["?"])], "send")

    def test_duplicate_ids_are_invalid_across_all_capabilities(self):
        for other in [entry("x"), entry("x", active=False), entry("x", name="other")]:
            with self.assertRaises(ValueError):
                discover([entry("x"), other], "send")

    def test_bad_identifiers_at_all_positions(self):
        invalid = ["", " ", "-a", ".a", "_a", "a b", "a/b", "a\n", "a\0b",
                   "a" * 65, "中", "Ω", "１２", "ſ", "K", "*", None, 1, True, [], {}]
        for value in invalid:
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    discover([], value)
                for bad in [entry(value), entry("x", name=value), entry("x", value)]:
                    with self.assertRaises(ValueError):
                        discover([bad], "send")

    def test_flags_require_literal_booleans(self):
        for flag in ("active", "tested"):
            for wrong in [0, 1, 0.0, 1.0, "true", None, [], {}]:
                bad = entry("y", name="unused", active=False)
                bad[flag] = wrong
                with self.assertRaises(ValueError):
                    discover([entry("ok"), bad], "send")

    def test_requires_list_and_purity_on_failure(self):
        for wrong in ["abc", {"a": 1}, ["a", None], [["a"]], ("a",), 1, None]:
            rows = [entry("ok"), dict(entry("x"), requires=wrong)]
            before = copy.deepcopy(rows)
            with self.assertRaises(ValueError):
                discover(rows, "send")
            self.assertEqual(rows, before)


if __name__ == "__main__":
    unittest.main()
