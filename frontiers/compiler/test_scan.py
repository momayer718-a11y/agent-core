import unittest
from dataclasses import replace

from frontiers.compiler.study import Request, Source, fixture, oracle, scan


class Tests(unittest.TestCase):
    def test_differential(self):
        for width in (1, 7, 64, 65, 128, 160):
            src, qs = fixture(n=150, tail=13, seed=width)
            expected = {q.key: oracle(src, q) for q in qs}
            for stream in (True, False):
                seen = []
                out, times, _ = scan(
                    src,
                    qs,
                    width,
                    stream=stream,
                    compact=True,
                    on_reply=lambda *x, seen=seen: seen.append(x),
                )
                self.assertEqual(out, expected)
                self.assertEqual(len(seen), len(qs))
                self.assertTrue(
                    all((out[k], times[k]) == (value, t) for k, value, t in seen)
                )
                self.assertEqual([x[2] for x in seen], sorted(times.values()))

    def test_same_row_and_scope(self):
        src = Source.make("A", [[(1, 2)], [(3, 4)]])
        q = Request("q", (1, 4), "A", src.snapshot, "p")
        batch = [
            q,
            replace(q, key="b", pair=(1, 2)),
            replace(q, key="c", pair=(1, 2), scope="p2"),
        ]
        out, times, stats = scan(src, batch, 20)
        self.assertEqual(out["q"].state, "absent")
        self.assertNotEqual(out["b"].subject, out["c"].subject)
        self.assertEqual(stats["pages"], 3)
        self.assertEqual(times, {"q": 2, "b": 1, "c": 3})
        self.assertEqual(scan(src, batch, 20, limit=1)[0]["q"].state, "unknown")
        with self.assertRaises(ValueError):
            scan(src, [q, q], 2)
        with self.assertRaises(ValueError):
            scan(replace(src, pages=()), batch, 2)

    def test_no_grant_or_stale_source(self):
        src, qs = fixture(3, 0)
        out, _, stats = scan(
            src,
            [
                replace(qs[0], allowed=False),
                replace(qs[1], tenant="other"),
                replace(qs[2], snapshot="old"),
            ],
            3,
        )
        self.assertEqual(stats["pages"], 0)
        self.assertEqual({x.state for x in out.values()}, {"unknown"})

    def test_latency(self):
        src, qs = fixture()
        a, t, stats = scan(src, qs, 1024, compact=True)
        b, s, slow = scan(src, qs, 1024, stream=False)
        self.assertEqual(a, b)
        self.assertEqual(sum(v <= 4 for v in t.values()), 1008)
        self.assertEqual(set(s.values()), {128})
        self.assertLess(stats["blocks"], slow["blocks"])
        self.assertGreater(stats["compiled_lanes"], slow["compiled_lanes"])
