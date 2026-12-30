"""Small complete worlds by Cartesian enumeration, without any graph code."""

import itertools
import random
import unittest

from corework.trace import trace
from tests.test_trace import case, event


def enumerate_worlds(uses, returns, bounds, markers):
    choices = []
    for t in uses.values():
        both = [
            (s, name)
            for name, (s, r) in returns.items()
            if bounds[s][0] <= r - t <= bounds[s][1]
        ]
        for s, (low, high) in bounds.items():
            # Multiple distinct unreported events may share a tick.
            if any(k > markers.get(s, -1) for k in range(t + low, t + high + 1)):
                both.append((s, None))
        choices.append(both)
    for world in itertools.product(*choices):
        receipts = [key for _, key in world if key is not None]
        if len(receipts) == len(set(receipts)):
            yield dict(zip(uses, world))


class EnumeratedCases(unittest.TestCase):
    def test_composed_reader_against_all_complete_worlds_on_small_draws(self):
        rng = random.Random(4157)
        shapes = set()
        for iteration in range(960):
            uses = {f"q{i}": rng.randrange(5) for i in range(1 + iteration % 4)}
            returns = {
                f"r{i}": (rng.choice("AB"), rng.randrange(7)) for i in range(rng.randrange(6))
            }
            bounds = {s: sorted([rng.randrange(4), rng.randrange(4)]) for s in "AB"}
            markers = {s: rng.choice((1, 4, 7, 7)) for s in "AB" if rng.randrange(8)}
            data = case(
                *(event("take", q, t) for q, t in uses.items()),
                *(event("release", k, t, s) for k, (s, t) in returns.items()),
                *(event("seal", "seen" + s, t, s, seen=7) for s, t in markers.items()),
                event("close", "seen", 7),
                windows=bounds,
            )
            focus = rng.choice(list(uses))
            info = trace(data, 8, focus=focus)
            worlds = list(enumerate_worlds(uses, returns, bounds, markers))
            same = {
                s for s in "AB" if any(all(pair[0] == s for pair in w.values()) for w in worlds)
            }
            all_in = all(max(uses.values()) + bounds[s][1] <= markers.get(s, -1) for s in "AB")
            self.assertEqual(info["complete"], all_in)
            self.assertEqual(set(info["fixed"]["sources"]), same)
            mixed = info["mixed"]
            self.assertEqual(mixed["feasible"], bool(worlds))
            shapes.add((bool(worlds), len(same), all_in))
            for q in uses:
                item = mixed["items"][q]
                self.assertEqual(set(item["sources"]), {w[q][0] for w in worlds})
                self.assertEqual(set(item["releases"]), {w[q][1] for w in worlds if w[q][1]})
                self.assertEqual(
                    set(item["unseen"]), {w[q][0] for w in worlds if w[q][1] is None}
                )
            self.assertEqual(set(mixed["alternatives"]), {w[focus][0] for w in worlds})
            for proof in [*mixed["alternatives"].values(), *info["fixed"]["examples"].values()]:
                decoded = {q: (p["source"], p["release"]) for q, p in proof.items()}
                self.assertIn(decoded, worlds)
            for s, proof in info["fixed"]["examples"].items():
                self.assertEqual({p["source"] for p in proof.values()}, {s})
            for src, certificate in [
                *info["fixed"]["rejected"].items(),
                (None, mixed["shortage"]),
            ]:
                if certificate:
                    subset = {k: uses[k] for k in certificate["takes"]}
                    b = bounds if src is None else {src: bounds[src]}
                    r = {k: v for k, v in returns.items() if v[0] in b}
                    self.assertFalse(list(enumerate_worlds(subset, r, b, markers)))
                    self.assertLess(certificate["available"], len(subset))
        self.assertEqual(
            shapes,
            {
                (f, s, c)
                for f, s in [(False, 0), (True, 0), (True, 1), (True, 2)]
                for c in (False, True)
            },
        )
