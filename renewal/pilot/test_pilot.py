"""Only in-memory or temporary deterministic fixtures. No desktop participants."""
from pathlib import Path
import tempfile
import unittest

from loam import surface, station as base, book
from . import station as st, world as w


class PilotTest(unittest.TestCase):
    def test_ground_and_five_never_rewarded(self):
        a,b = map(set, w.origin())
        self.assertEqual((len(a & b), a-b, b-a), (17, {78}, {80}))
        original = book.replay()
        self.assertEqual(sorted(a), original['15-D3']['view']['fruit'])
        self.assertEqual(surface.dump(w.parameters())+'\n', (w.HERE/'orders.json').read_text())
        for block in w.BLOCKS:
            for stage in (2,3,4):
                order = w.weather(block, stage)
                self.assertEqual(sorted(order), list(range(100)))
                self.assertTrue(w.HIDDEN <= set(order[68:]))
                record = dict(answer=dict(picks=order[:50]), view=dict(fruit=[]))
                self.assertEqual(w.handoff(block, stage, 'L', record), sorted(order[50:68]))
                record['answer']['picks'] = sorted(w.HIDDEN)
                self.assertEqual(w.handoff(block, stage, 'L', record), sorted(order[:18]))

    def test_phase_and_payoff(self):
        y = frozenset(range(50))
        f = frozenset(range(18))
        z = w.alter(y, f, list(reversed(range(100))))
        self.assertEqual(len(z), 50)
        self.assertEqual(y & f, z & f)
        self.assertFalse((y ^ z) & w.HIDDEN)
        self.assertEqual(w.alter(f, f, list(range(100))), f)
        record = dict(answer=dict(picks=sorted(y)), view=dict(fruit=sorted(f)))
        for g in (2, 3, 4):
            for lane in 'LUV':
                old = w.handoff(1, g, 'L', record)
                current = w.handoff(1, g, lane, record)
                self.assertEqual(current == old, (g,lane) not in ((2,'U'),(4,'V')))

    def test_seal_merge_recovery_and_source_drift(self):
        with tempfile.TemporaryDirectory() as d:
            root, gate, lab = [Path(d)/x for x in ('store','term','host')]
            root.mkdir()
            gate.mkdir()
            plan = st.prepare(root, gate, lab)
            total = 0
            for n in (4, 2, 2, 2):
                hist, roster, state = st.snapshot(root, plan, write=True)
                self.assertEqual(len(hist), total)
                self.assertEqual(len(state['pending']), n)
                for name, _, _ in state['pending']:
                    p = gate/name
                    self.assertIn('采集盘', surface.submit(p, ['see']))
                    self.assertNotIn('已封存', surface.submit(p, ['try','x<3']))
                    self.assertIn('已封存', surface.submit(p, ['end']))
                total += n
            h, roster, state = st.snapshot(root, plan, write=True)
            self.assertTrue(state['complete'])
            self.assertEqual(len(h), 10)
            self.assertEqual(len(list((root/'archive').glob('*.sqlite'))), 10)
            self.assertEqual(h, st.snapshot(root, st.verify(root))[0])
            for c, name in roster:
                self.assertEqual((gate/name).read_bytes(), base.CLOSED)
                self.assertFalse(base.database(gate, name).exists())
            (root/'frozen'/'orders.json').write_text('[]')
            with self.assertRaises(ValueError):
                st.verify(root)

    def test_exclude_earlier_but_preserve_legitimate_forks(self):
        first = w.wave(1, {})
        self.assertEqual(len(first), 4)
        self.assertEqual({c['model'] for c in first}, {'gpt-5.6-luna', 'gpt-6-sol'})
        with self.assertRaises(ValueError):
            w.wave(2, {})
        h = {c['id']: w.derive(c, dict(seq=i, see=1, reject=0, end='x<5', **{'try': []}))
             for i,c in enumerate(first, 1)}
        for c in w.wave(2, h):
            if '3L' in c['tags']:
                self.assertTrue({'3V','4L','4V'} <= set(c['tags']))
