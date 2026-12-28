import unittest
from itertools import product

from frontiers.composition.study import (
    Edit,
    alternatives,
    audit,
    compile_bounds,
    materialize,
    run,
    select,
)


class Composition(unittest.TestCase):
    def test_independent_four_row_rebuild(self):
        # Every destination and every absent/other-row reference on four rows.
        base = (0, 0, 1, 1)
        refs = [[None] + [j for j in range(4) if j != i] for i in range(4)]
        for dest in product((0, 1), repeat=4):
            for cites in product(*refs):
                edits = tuple(
                    Edit(i, dest[i], cites[i], i % 2 == 0 and cites[i] is not None)
                    for i in range(4)
                )
                for late in (False, True):
                    bounds = compile_bounds(base, edits, late=late)
                    valid = []
                    for mask in range(16):
                        safe = not any(audit(base, edits, mask, late=late))
                        self.assertEqual(all(b.holds(mask) for b in bounds), safe)
                        if safe:
                            valid.append(mask)
                    # Lexicographically prefer earlier proposals, after count.
                    best = max(
                        valid,
                        key=lambda x: (x.bit_count(), f"{x:04b}"[::-1]),
                    )
                    self.assertEqual(select(len(edits), bounds)[0], best)

    def test_conditional_exchange_and_three_way_failure(self):
        base = (0, 0, 0, 1, 1, 1)
        edits = [Edit(0, 1), Edit(1, 1), Edit(2, 1)]
        self.assertEqual(dict(alternatives(base, edits))["pairwise"], 7)
        self.assertEqual(audit(base, edits, 7), (True, False))
        self.assertEqual(select(3, compile_bounds(base, edits))[0], 3)
        edits.append(Edit(3, 0))
        self.assertEqual(select(4, compile_bounds(base, edits))[0], 15)
        self.assertEqual(dict(alternatives(base, edits))["serial"], 11)

    def test_later_write_changes_an_earlier_read(self):
        base = (0, 0, 1, 1)
        edits = [Edit(0, 0, 2), Edit(2, 0)]
        self.assertEqual(dict(alternatives(base, edits))["read_once"], 3)
        self.assertEqual(audit(base, edits, 3, late=True), (False, True))
        self.assertEqual(select(2, compile_bounds(base, edits, late=True))[0], 1)
        edits[0] = Edit(0, 0, 2, template=True)
        self.assertEqual(select(2, compile_bounds(base, edits, late=True))[0], 3)
        self.assertEqual(materialize(base, edits, 3, late=True)[1], {0: 0})
        self.assertEqual(audit(base, edits, 3, late=True), (False, False))

    def test_invalid_contract(self):
        base = (0, 0, 1)
        for edits in (
            [Edit(0, 1), Edit(0, 0)],
            [Edit(2, 0)],
            [Edit(0, 0, -1)],
            [Edit(0, 7)],
            [Edit(1, 0, template=True)],
            [Edit(0, 1, 0)],
        ):
            with self.assertRaises(ValueError):
                compile_bounds(base, edits)

    def test_small_limit_trades_optimality_for_bounded_search(self):
        base = (0, 0, 1, 1)
        edits = [Edit(0, 1), Edit(1, 0, 0), Edit(2, 1, 0)]
        bounds = compile_bounds(base, edits)
        self.assertEqual(select(3, bounds)[0], 6)
        pick, _, width, fallback = select(3, bounds, limit=2)
        self.assertEqual((pick, width, fallback), (1, 3, 1))
        self.assertEqual(audit(base, edits, pick), (False, False))

    def test_reference_experiment(self):
        for local, n, n_late in ((True, 1185, 1330), (False, 1187, 1332)):
            data = run(local)["outcomes"]
            self.assertEqual(data["split"]["edits"], n)
            self.assertEqual(data["late_split"]["edits"], n_late)
            self.assertGreater(data["unsafe_rebind"]["invalid"], 0)
