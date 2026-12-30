"""Standalone contract tests for inclusion-minimal column sets."""

from copy import deepcopy
from itertools import combinations
import unittest

from corework.splitsets import minimal


class Number(int):
    pass


class Sequence(list):
    pass


class Imitation:
    def __index__(self):
        raise AssertionError("must not coerce")

    def __eq__(self, other):
        raise AssertionError("must not compare")

    def __iter__(self):
        raise AssertionError("must not iterate")


class SolutionTests(unittest.TestCase):
    def test_no_edges(self):
        for width in range(13):
            self.assertEqual(minimal(width, []), [[]])

    def test_empty_edge(self):
        self.assertEqual(minimal(0, [[], []]), [])
        self.assertEqual(minimal(12, [[11], [], [0]]), [])

    def test_all_minimal_not_only_shortest(self):
        self.assertEqual(minimal(3, [[1, 0], [2, 1]]), [[1], [0, 2]])
        self.assertEqual(minimal(6, [[5, i] for i in range(5)]),
                         [[5], [0, 1, 2, 3, 4]])

    def test_lex_order_not_numeric_bit_order(self):
        self.assertEqual(minimal(4, [[3, 2], [0, 1]]),
                         [[0, 2], [0, 3], [1, 2], [1, 3]])

    def test_triangle_has_no_singleton_solution(self):
        self.assertEqual(minimal(3, [[0, 1], [1, 2], [2, 0]]),
                         [[0, 1], [0, 2], [1, 2]])

    def test_dominance_repetition_and_irrelevant_columns(self):
        self.assertEqual(minimal(12, [[1, 3, 11], [11, 3], [3, 11], [11, 3]]),
                         [[3], [11]])
        self.assertEqual(minimal(12, [[11, 0]]*20000 + [[11]]), [[11]])

    def test_one_full_edge(self):
        self.assertEqual(minimal(12, [list(reversed(range(12)))]), [[i] for i in range(12)])

    def test_all_nonempty_edges(self):
        edges = [[i for i in range(12) if s & (1 << i)] for s in range(1, 4096)]
        self.assertEqual(minimal(12, edges), [list(range(12))])

    def test_large_family(self):
        edges = list(map(list, combinations(range(12), 7)))
        expected = list(map(list, combinations(range(12), 6)))
        self.assertEqual(len(expected), 924)
        self.assertEqual(minimal(12, edges), expected)

    def test_no_mutation_or_alias(self):
        edges = [[3, 1], [1, 0], [3, 1]]
        saved = deepcopy(edges)
        answers = minimal(4, edges)
        answers[0].append(2)
        self.assertEqual(edges, saved)
        self.assertEqual(answers[1], [0, 3])
        self.assertEqual(minimal(4, edges), [[1], [0, 3]])
        empty = minimal(0, [])
        empty[0].append(7)
        self.assertEqual(minimal(0, []), [[]])


class InputTests(unittest.TestCase):
    def test_width(self):
        for bad in (-1, 13, 2**80, 2.0, True, False, "2", None, [], Number(2), Imitation()):
            self.assertRaises(ValueError, minimal, bad, [])

    def test_outer_list(self):
        for bad in (None, "0", {0: []}, 0, False, (), iter(()), Sequence(), Imitation()):
            self.assertRaises(ValueError, minimal, 3, bad)

    def test_inner_list(self):
        for bad in (None, "0", {}, 0, False, (), iter(()), Sequence([1]), Imitation()):
            self.assertRaises(ValueError, minimal, 3, [bad])
            self.assertRaises(ValueError, minimal, 3, [[], bad])

    def test_column_must_be_plain_and_in_range(self):
        for bad in (-1, 3, 2**70, True, False, 1.0, "1", None, {}, [], Number(0), Imitation()):
            self.assertRaises(ValueError, minimal, 3, [[bad]])
            self.assertRaises(ValueError, minimal, 3, [[1], [], [0, 2, bad]])
        self.assertRaises(ValueError, minimal, 0, [[0]])
        self.assertRaises(ValueError, minimal, 12, [[12]])

    def test_duplicates_even_in_redundant_edges(self):
        for edges in ([[1, 1]], [[0], [0, 2, 0]], [[], [2, 1, 2]], [[0], [0], [0, 0]]):
            self.assertRaises(ValueError, minimal, 3, edges)


if __name__ == "__main__":
    unittest.main()
