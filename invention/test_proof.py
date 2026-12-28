from itertools import combinations, product
from unittest import TestCase

from .baseline import sequential
from .proof import check, maximal_safe
from .theatre import World, canonical, suite
from .trial import certificate_size, trial


def powerset(s):
    return [part for n in range(len(s) + 1) for part in combinations(s, n)]


class Independent(TestCase):
    def test_every_monotone_completion(self):
        # Truth table enumeration does not use the recognition algorithm.
        masks = tuple(range(1, 8))
        models = {}
        for results in powerset(masks):
            if any(a & b == a and b not in results for a in results for b in masks):
                continue
            small = tuple(
                a for a in results if not any(a != b and b & a == b for b in results)
            )
            models[small] = set(results)
        self.assertEqual(len(models), 19)
        for flags in product((None, True, False), repeat=7):
            tape = [(i, v) for i, v in enumerate(flags, 1) if v is not None]
            valid = {
                guess
                for guess, ans in models.items()
                if all((q in ans) == y for q, y in tape)
            }
            for guess in models:
                result = check(7, guess, tape)
                expected = (
                    "unknown"
                    if not valid
                    else (
                        "reject"
                        if guess not in valid
                        else ("verified" if len(valid) == 1 else "unknown")
                    )
                )
                self.assertEqual(result.state, expected)
                if result.gap is not None and expected == "unknown":
                    self.assertEqual(
                        {result.gap in models[x] for x in valid}, {False, True}
                    )

    def test_independent_four_item_frontiers(self):
        for edges in powerset(tuple(range(1, 16))):
            if canonical(edges) != edges:
                continue
            good = [q for q in range(16) if not any(x & q == x for x in edges)]
            largest = tuple(
                x for x in good if not any(x & y == x and x != y for y in good)
            )
            self.assertEqual(maximal_safe(15, edges), largest)
            w = World("small", tuple("abcd"), edges)
            self.assertEqual(trial(w, sequential)["status"], "verified")

    def test_incomplete_claims(self):
        w = World("empty", ("a", "b"), ())
        guessed = trial(w, lambda items, ask: [])
        self.assertTrue(guessed["exact"])
        self.assertEqual(guessed["status"], "unknown")
        for solve in (
            lambda i, q: q([["c"]]),
            lambda i, q: q([frozenset(i)]),
            lambda i, q: q([["a", "a"]]),
            lambda i, q: q([[]] * 33),
            lambda i, q: [("a",), ("a",)],
        ):
            self.assertEqual(trial(w, solve)["status"], "reject")
        self.assertEqual(trial(w, sequential, limit=0)["reason"], "limit")
        self.assertEqual(check(3, (), [(3, False), (1, True)]).state, "unknown")
        self.assertEqual(check(3, (), [(3, False)], monotone=False).state, "unknown")

    def test_format_and_independent_limits(self):
        single = World("single", ("first",), (1,))
        for output in ([["first"]], [{"first"}], (("first",),)):

            def worker(items, ask, r=output):
                ask([items])
                return r

            self.assertEqual(trial(single, worker)["status"], "reject")
        huge = tuple(3 << (2 * i) for i in range(32))
        full = 2**64 - 1
        self.assertEqual(
            check(full, huge, [(x, True) for x in huge]).reason, "verifier-limit"
        )
        self.assertEqual(certificate_size(full, huge), 32 + 2**32)
        self.assertEqual(certificate_size(3, (1, 2)), 2)
        self.assertEqual(certificate_size(3, ()), 1)

    def test_fixtures(self):
        for split, n in (("dev", 24), ("test", 96), ("shift", 32)):
            cases = list(suite(split))
            self.assertEqual(len(cases), n)
            self.assertEqual(len({w.items for w in cases}), n)
            for w in cases:
                self.assertEqual(canonical(w.truth), w.truth)
                self.assertEqual(len(set(w.items)), len(w.items))
