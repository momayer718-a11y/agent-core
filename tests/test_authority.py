"""Contract tests. Only the import of check needs adjusting in a package."""

import itertools
import json
import unittest

from corework.authority import check


SCOPE = ("reader", "review", "sheet.1")


def grant(epoch=1, active=True, **changes):
    row = dict(zip(("principal", "action", "item"), SCOPE))
    return dict(row, epoch=epoch, active=active) | changes


class AuthorityTests(unittest.TestCase):
    def decision(self, rows, epoch, expected, scope=SCOPE):
        result = check(rows, *scope, epoch)
        self.assertIs(type(result), dict)
        self.assertEqual(set(result), {"allowed", "reason"})
        self.assertIs(result["allowed"], expected == "granted")
        self.assertEqual(result["reason"], expected)

    def test_exact_scope_and_absence(self):
        self.decision([], 1, "no_grant")
        self.decision([grant()], 1, "granted")
        for key, replacement in zip(("principal", "action", "item"), ("Reader", "view", "sheet.10")):
            with self.subTest(key=key):
                self.decision([grant(**{key: replacement})], 1, "no_grant")
                self.decision([grant(), grant(8, False, **{key: replacement})], 1, "granted")

    def test_revoke_then_reauthorize(self):
        rows = [grant()]
        self.decision(rows, 2, "future_epoch")
        rows.append(grant(2, False))
        self.decision(rows, 1, "stale_epoch")
        self.decision(rows, 2, "revoked")
        rows.extend([grant(3), grant(1), grant(2, False)])
        self.decision(rows, 1, "stale_epoch")
        self.decision(rows, 2, "stale_epoch")
        self.decision(rows, 3, "granted")
        self.decision(rows, 4, "future_epoch")

    def test_gaps_large_integers_and_numeric_order(self):
        big = 10**60
        for rows in itertools.permutations([grant(9, False), grant(10), grant(3)]):
            self.decision(list(rows), 10, "granted")
        self.decision([grant(big), grant(big-1, False)], big, "granted")
        self.decision([grant(big, False), grant()], big-1, "stale_epoch")

    def test_identical_duplicates(self):
        self.decision([grant(), grant()], 1, "granted")
        self.decision([grant(1, False)]*2, 1, "revoked")

    def test_latest_conflict_is_order_independent(self):
        mixed = [grant(1), grant(2), grant(2, False), grant(2)]
        for rows in itertools.permutations(mixed):
            self.decision(list(rows), 2, "conflict")
            self.decision(list(rows), 1, "stale_epoch")
            self.decision(list(rows), 3, "future_epoch")
            self.decision(list(rows)+[grant(3)], 3, "granted")

    def test_other_scopes_do_not_share_conflicts(self):
        others = [grant(1, flag, item="sheet.2") for flag in (False, True)]
        self.decision(others+[grant()], 1, "granted")

    def test_id_endpoints(self):
        for value in ("0", "Z", "a", "0_.-", "z"*64, "A"+"."*63):
            row = grant(principal=value, action=value, item=value)
            self.decision([row], 1, "granted", (value,)*3)

    def test_invalid_id_in_each_position(self):
        bad = ("", ".", "_a", "-x", "x"*65, "*", "x*", " ", "x\n", "\rx", "a/b",
               "x\x00", "Ａ", "中", "é", "a\u200b", "a b", 1, 1.0, True, None, [], {})
        for i, field in enumerate(("principal", "action", "item")):
            for value in bad:
                with self.subTest(field=field, value=value):
                    request = list(SCOPE)
                    request[i] = value
                    with self.assertRaises(ValueError):
                        check([], *request, 1)
                    with self.assertRaises(ValueError):
                        check([grant(), grant(**{field: value})], *SCOPE, 1)

    def test_epoch_rejects_non_positive_and_bool(self):
        for bad in (True, False, 0, -1, 1.0, "1", None, [], {}):
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):
                    check([grant()], *SCOPE, bad)
                with self.assertRaises(ValueError):
                    check([grant(bad)], *SCOPE, 1)

    def test_flag_requires_bool_even_when_row_cannot_win(self):
        for flag in (1, 0, 1.0, "true", "false", [], {}, None):
            for extra in ({}, {"principal": "someone-else"}):
                with self.assertRaises(ValueError):
                    check([grant(5), grant(1, flag, **extra)], *SCOPE, 5)

    def test_container_and_shape(self):
        for bad in (None, True, {}, (grant(),), "", 0, iter([grant()])):
            with self.assertRaises(ValueError):
                check(bad, *SCOPE, 1)
        for bad in (None, True, 0, "", [], {}, grant(other="x"), grant(Active=False)):
            with self.assertRaises(ValueError):
                check([grant(), bad], *SCOPE, 1)
        for field in grant():
            row = grant()
            del row[field]
            with self.assertRaises(ValueError):
                check([row], *SCOPE, 1)

    def test_pure_json_and_no_cached_grant(self):
        rows = [grant(9), grant(1), grant(2, False)]
        before = json.dumps(rows)
        result = check(rows, *SCOPE, 9)
        self.assertEqual(before, json.dumps(rows))
        self.assertEqual(result, json.loads(json.dumps(result)))
        result["allowed"] = False
        self.decision(rows, 9, "granted")
        self.decision([], 9, "no_grant")
        self.decision(rows+[grant(10, False)], 9, "stale_epoch")
        self.assertEqual(before, json.dumps(rows))

    def test_recovery_requires_the_complete_snapshot(self):
        # An identical old copy is compatible with two different histories.
        first = [grant()]
        restored = json.loads(json.dumps(first))
        complete = first+[grant(2, False)]
        self.decision(complete, 1, "stale_epoch")
        self.decision(restored, 1, "granted")
        self.decision(restored+complete, 1, "stale_epoch")
        self.decision(complete+[grant(3)], 1, "stale_epoch")

    def test_long_reverse_history(self):
        rows = [grant(i, i % 2 == 1) for i in range(10000, 0, -1)]
        self.decision(rows, 10000, "revoked")
        self.decision(rows, 9999, "stale_epoch")


if __name__ == "__main__":
    unittest.main()
