"""Regression tests against sealed, public pages only."""
from dataclasses import replace
import json
import unittest

from . import report
from . import review as r


class ReplayTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.h, cls.atlas = r.book.replay(), r.atlas_masks()
        r.verify_sources(cls.h, cls.atlas)
        cls.e, cls.w = r.inspect(cls.h)
        r.check_bitmaps(cls.w, cls.atlas)
        cls.p = [v for v in cls.e if v.arm == 'P']
        cls.candidates = [q for q in cls.w if q.first.arm == 'P' and q.first.exact]

    def test_reject_missing_or_changed_observations(self):
        bad = dict(self.atlas)
        bad.pop('22-P1')
        with self.assertRaisesRegex(ValueError, 'incomplete pages'):
            r.verify_sources(self.h, bad)
        for changes in (dict(score=-777), dict(version='other'), dict(code='0'),
                        dict(fruit='0' * 25), dict(shape='0' * 25)):
            bad['22-P1'] = dict(self.atlas['22-P1'], **changes)
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                r.verify_sources(self.h, bad)

    def test_control_needs_matched_conditions(self):
        p, s = self.h['08-P2'], self.h['08-S2']
        r.compare_sibling(p, s)
        for key in ('arm', 'seed', 'model', 'gen', 'cost'):
            bad = dict(s, case=dict(s['case'], **{key: None}))
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, 'bad cut'):
                r.compare_sibling(p, bad)
        for changes in (dict(fruit=[]), dict(cost=1-s['view']['cost'])):
            with self.assertRaisesRegex(ValueError, 'bad cut'):
                r.compare_sibling(p, dict(s, view=dict(s['view'], **changes)))

    def test_reject_misaligned_windows_and_damaged_counts(self):
        a, b = self.w[0], self.w[1]
        with self.assertRaisesRegex(ValueError, 'unrelated'):
            r.window(self.h, a.first, b.last)
        with self.assertRaisesRegex(ValueError, 'bitmap'):
            r.check_bitmaps([replace(a, dry_out=a.dry_out + 1)], self.atlas)

    def test_pair_reference_and_denominators(self):
        self.assertFalse(r.same(set(), set()))
        summary = r.summarize(self.e, self.w, 'P')
        self.assertEqual([summary[k] for k in ('edges', 'cover', 'maximum', 'same', 'same_cover',
                                                'same_max', 'same_exposed', 'same_changed')],
                         [128, 118, 57, 15, 15, 13, 2, 15])
        self.assertEqual(sum(e.exposed for e in self.p), 5)
        self.assertEqual(summary['pair'], {(1, 0): 15, (0, 1): 1, (0, 0): 112})
        self.assertEqual([e.a for e in self.p if e.sibling], ['08-P1'])
        for k in ('08-P1', '08-S2'):
            self.assertEqual(self.h[k]['info']['end'], 'y<5')
        self.assertNotEqual(r.picks(self.h['08-S1']), r.picks(self.h['08-S2']))
        self.assertEqual([sum(e.exact for e in self.p if e.b.endswith(str(i)))
                          for i in range(1, 5)], [8, 0, 2, 5])

    def test_three_person_windows_exclude_censored_ends(self):
        self.assertEqual(len(self.e), 512)
        self.assertEqual(len(self.w), 384)
        follow = self.candidates
        self.assertEqual(len(follow), 10)
        self.assertEqual(len({q.first.a[:2] for q in follow}), 9)
        self.assertEqual({q.first for q in follow},
                         {e for e in self.p if e.exact and not e.b.endswith('4')})
        self.assertEqual([q.first.a for q in follow if q.cut_end], ['08-F0'])
        self.assertTrue(all(q.strict_subset and not q.same_three and not q.dry_out
                            and q.first.fee == 0 and q.last.fee == 1 for q in follow))
        self.assertEqual(sorted(q.harvest for q in follow), [12, 13] + [18] * 8)
        self.assertEqual(sum(q.dry_in > 0 for q in follow), 8)
        self.assertEqual(sum(r.picks(self.h[q.last.b]) == r.fruits(self.h[q.last.b])
                             for q in follow), 2)

    def test_repeated_without_action_influence(self):
        for arm, exact, eligible, triple, seeds in [('R', 36, 27, 16, 10),
                                                   ('S', 0, 0, 0, 0), ('D', 0, 0, 0, 0)]:
            d = r.summarize(self.e, self.w, arm)
            self.assertEqual((d['same'], d['eligible'], d['triple'], d['seeds']),
                             (exact, eligible, triple, seeds))
            self.assertEqual(d['triple_changed'], 0)
        for q in self.w:
            if q.same_three:
                self.assertEqual((q.first.arm, q.original), ('R', 50))
                self.assertFalse(q.first.changed or q.last.changed)
                for k in (q.first.a, q.first.b, q.last.b):
                    self.assertEqual(len(r.fruits(self.h[k])), 100)

    def test_delete_at_different_handoffs(self):
        a, b, c = [self.h[k] for k in ('22-F0', '22-P1', '22-P2')]
        self.assertEqual(r.fruits(b), r.crop(b, r.picks(a) - {0, 42}))
        for p in (0, 42):
            self.assertIn(p, r.picks(a) & r.picks(b) & r.picks(c))
            self.assertNotIn(p, r.fruits(b))
            self.assertIn(p, r.fruits(c))
            self.assertEqual(r.fruits(b), r.crop(b, r.picks(a) - {p}))
            self.assertEqual((r.fruits(c) - {p}) | {68}, r.crop(c, r.picks(b) - {p}))

    def test_position_counts(self):
        for arm, counts in {'P': [951, 458, 419, 419], 'D': [380, 0, 0, 0],
                            'S': [1226, 192, 150, 0], 'R': [550, 0, 0, 0]}.items():
            d = r.summarize(self.e, self.w, arm)
            self.assertEqual(d['flow'], counts)
            if arm == 'P':
                self.assertEqual((d['forced'], d['linked'], d['linked_seeds']), (409, 77, 31))
        for q in self.w:
            self.assertTrue(set(q.required) <= set(q.taken) <= set(q.grown) <= set(q.filled))

    def test_published_tables_and_unique_keys(self):
        raw = report.ledger(self.w)
        self.assertEqual(raw, (r.HERE / 'windows.jsonl').read_text())
        self.assertEqual(report.report(self.e, self.w), (r.HERE / 'REVIEW.md').read_text())
        rows = [json.loads(line) for line in raw.splitlines()]
        self.assertEqual(len({(v['A'], v['B'], v['C']) for v in rows}), 384)
        q = next(v for v in rows if v['A'] == '22-F0' and v['arm'] == 'P')
        self.assertEqual(q['B_needed'], '00 42')


if __name__ == '__main__':
    unittest.main()
