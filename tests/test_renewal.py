"""Contract and boundary tests for a single ticket."""

import copy
import unittest

from corework.renewal import anchor


A = "0123456789abcdef" * 4
B = "0" * 64


def obs(seq, state="verified", evidence=A, epoch=1):
    return dict(seq=seq, epoch=epoch, state=state, evidence=evidence)


class RenewalTests(unittest.TestCase):
    def test_empty_or_unverified_end(self):
        self.assertIsNone(anchor([]))
        for state in ("unknown", "conflict"):
            for value in (None, A, B):
                end = obs(8, state, value)
                self.assertIsNone(anchor([end]))
                self.assertIsNone(anchor([obs(1), end]))

    def test_seq_is_neither_position_nor_last_sighting(self):
        seq = 10**30
        self.assertEqual(anchor([obs(seq, epoch=6)]), seq)
        self.assertEqual(anchor([obs(seq), obs(seq + 2), obs(seq + 90)]), seq)
        self.assertIs(type(anchor([obs(1)])), int)

    def test_only_verified_rows_compare_evidence(self):
        history = [obs(2), obs(5, "unknown", B), obs(9, "unknown", None)]
        self.assertIsNone(anchor(history))
        self.assertEqual(anchor(history + [obs(11)]), 2)
        self.assertEqual(anchor(history + [obs(11, evidence=B)]), 11)

    def test_conflict_is_a_barrier_even_with_matching_evidence(self):
        for value in (None, A, B):
            history = [
                obs(2), obs(4, "unknown", None), obs(5, "conflict", value),
                obs(9, "unknown", A), obs(11), obs(20),
            ]
            self.assertEqual(anchor(history), 11)

    def test_epoch_boundary_during_missing_pages(self):
        history = [
            obs(1), obs(4, "unknown", None, 8), obs(7, "unknown", A, 8),
            obs(8, epoch=8), obs(9, epoch=8),
        ]
        self.assertEqual(anchor(history), 8)
        self.assertEqual(anchor(history + [obs(10, epoch=12)]), 10)

    def test_return_to_old_version_opens_new_span(self):
        history = [
            obs(1), obs(2, evidence=B), obs(3, "unknown", A), obs(4, evidence=B),
            obs(7), obs(11, "unknown", B), obs(12),
        ]
        self.assertEqual(anchor(history[:4]), 2)
        self.assertEqual(anchor(history), 7)

    def test_unverified_prefix_cannot_seed_a_span(self):
        rows = [obs(5, "unknown", A), obs(7, "unknown", A), obs(9)]
        self.assertEqual(anchor(rows), 9)

    def test_replay_is_pure_including_after_other_tickets(self):
        rows = [obs(7), obs(9, "unknown", None), obs(10)]
        before = copy.deepcopy(rows)
        ids = [id(row) for row in rows]
        self.assertEqual(anchor(rows), 7)
        self.assertEqual(anchor([obs(8)]), 8)
        self.assertEqual(anchor(rows), 7)
        self.assertEqual(rows, before)
        self.assertEqual([id(row) for row in rows], ids)

    def test_strict_containers(self):
        for bad in (None, False, 1, 1.2, "abc", {}, (), (obs(1),), iter([])):
            with self.assertRaises(ValueError):
                anchor(bad)
        for bad in (None, False, 1, 1.2, "abc", [], (), {}, list(obs(1).items())):
            with self.assertRaises(ValueError):
                anchor([bad])

    def test_fields_are_exact_even_on_missing_pages(self):
        row = obs(1, "unknown", None)
        for key in row:
            with self.assertRaises(ValueError):
                anchor([{k: v for k, v in row.items() if k != key}])
        for key in ("effect", "Seq", 0):
            with self.assertRaises(ValueError):
                anchor([{**row, key: 0}])

    def test_bad_ordinals_and_types(self):
        for key in ("seq", "epoch"):
            for bad in (-2, 0, True, False, 1.0, "1", None, [], {}):
                with self.subTest(key=key, value=bad), self.assertRaises(ValueError):
                    anchor([{**obs(1), key: bad}])

    def test_observation_order_cannot_be_repaired_by_sorting(self):
        for rows in (
            [obs(8), obs(8)],
            [obs(8), obs(8, epoch=2)],
            [obs(8), obs(7, "unknown", None)],
            [obs(1, epoch=3), obs(2, "conflict", None, 2), obs(3, epoch=5)],
        ):
            with self.assertRaises(ValueError):
                anchor(rows)

    def test_bad_state(self):
        for bad in ("", "Verified", "verified\n", "stale", True, 1, None, {}, []):
            with self.assertRaises(ValueError):
                anchor([obs(1, bad)])

    def test_digest_is_full_lowercase_hex_or_allowed_null(self):
        with self.assertRaises(ValueError):
            anchor([obs(1, evidence=None)])
        for state in ("verified", "unknown", "conflict"):
            for bad in (
                "", A[:-1], A + "a", A + "\n", " " + A[1:], A.upper(), "０" * 64,
                "g" * 64, True, 1, [], {}, A.encode(),
            ):
                with self.subTest(state=state, value=bad), self.assertRaises(ValueError):
                    anchor([obs(1, state, bad)])

    def test_validate_obsolete_history_and_failed_input_is_unchanged(self):
        for end in (obs(7, epoch=9), obs(7, "unknown", None, 9)):
            rows = [obs(1, evidence="bad"), obs(2, "conflict", None), end]
            before = copy.deepcopy(rows)
            with self.assertRaises(ValueError):
                anchor(rows)
            self.assertEqual(rows, before)

    def test_long_gap(self):
        rows = [obs(1)] + [obs(n, "unknown", None) for n in range(2, 100_001)]
        self.assertIsNone(anchor(rows))
        self.assertEqual(anchor(rows + [obs(100_001)]), 1)


if __name__ == "__main__":
    unittest.main()
