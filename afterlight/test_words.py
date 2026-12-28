"""Spelling recurrence is a different test from a real transmission."""
import unittest
from .words import census
from .relay.test_relay import fixture
from .relay import world as w


class Words(unittest.TestCase):
    def test_never_count_abstention(self):
        h=fixture('stop')
        d=census(h)
        self.assertFalse(any(d['counts'].values()))
        self.assertEqual(d['silent'],[])
        h.pop('03-55-K')
        self.assertRaises(ValueError,census,h)

    def test_same_landing_different_spelling(self):
        h=fixture('first')
        d=census(h)
        r=next(r for r in d['rows'] if r['match'])
        k=w.key(3,r['seed'],r['route'])
        f=h[k]
        h[k]=w.derive(f['case'],dict(f['info'],end='iu'+r['word']))
        e=census(h)
        self.assertEqual(e['counts']['same'],d['counts']['same'])
        self.assertEqual(e['counts']['match'],d['counts']['match']-1)
        self.assertEqual(e['counts']['echo'],d['counts']['echo'])

    def test_preview_counts_even_if_not_submitted(self):
        h=fixture('first')
        d=census(h)
        r=next(r for r in d['rows'] if r['gap'])
        k=w.key(2,r['seed'],r['route'])
        f=h[k]
        h[k]=w.derive(f['case'],{**f['info'],'try':[r['word']]})
        e=census(h)
        self.assertEqual(e['counts']['gap'],d['counts']['gap']-1)
        self.assertEqual(e['counts']['missing'],d['counts']['missing'])
        h[w.key(3,r['seed'],r['route'])]['case']['incident']=99
        self.assertRaises(ValueError,census,h)
