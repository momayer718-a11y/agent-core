"""Cost, reversal, tie and loss of labels checked on fixtures, with no participant input."""
from copy import deepcopy
from itertools import permutations
import unittest

from . import draw, optimum as opt, results as r, world as w


def fixture(c,seq,skip=False):
    panel=c['view']
    ports=panel['ports']
    indices=(range(len(ports)) if panel['cap'] else
             [row.index(max(row)) for row in panel['table']])
    expr=None if skip else ''.join(ports[i] for i in indices)
    return w.derive(c,{'try':[],'end':expr,'seq':seq,'see':1,'reject':0})


class Outcomes(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.wave=w.wave(1)
        cls.raw={c['id']:fixture(c,i) for i,c in enumerate(cls.wave,1)}
        cls.data=r.analyze(cls.raw)

    def test_invert_display(self):
        for row in self.data['rows']:
            panel=self.raw[row['id']]['view']
            p=w.pairing(row['b'])
            assignment=row['assignment']
            display=''.join(panel['ports'][p['cols'].index(assignment[i])] for i in p['rows'])
            self.assertEqual(display,row['expr'])
            self.assertEqual(sorted(row['shape'],reverse=True),list(row['shape']))
            self.assertEqual(sum(row['shape']),len(panel['ports']))

    def test_uncapped_maxima(self):
        stats=self.data['stats']
        self.assertEqual(stats['all-F-AB']['opt'],20)
        self.assertEqual(stats['all-F-AB']['visits'],[18,2,0,0])
        self.assertEqual(stats['held-F-AB']['pairs'],[4,1,0])
        self.assertEqual(stats['all-F-XY']['pairs'],[0,10,0])
        self.assertEqual(stats['all-F-XY']['net'],0)
        for g in ('AB','XY'):
            self.assertEqual(stats['all-C-'+g]['visits'],[0,20,0,0])
            self.assertEqual(stats['all-C-'+g]['gap'],0)
        for q in self.data['pairs']:
            if q['kind']=='XY':
                self.assertTrue(q['same_indexed_action'])
                self.assertEqual(q['indexed'],0)
            if q['m']=='C':
                self.assertEqual(q['form_distance'],0)

    def test_missing(self):
        seats={c['id']:fixture(c,i,True) for i,c in enumerate(self.wave,1)}
        stats=r.analyze(seats)
        self.assertTrue(all(q['relation']=='pass' and q['indexed'] is None for q in stats['pairs']))
        self.assertTrue(all(z['net'] is None for z in stats['effects']))
        self.assertIn('未交',r.note(stats))
        self.assertEqual(r.analyze({})['effects'],[])

    def test_repeated_names_and_missing_zeros(self):
        for b in draw.GROUPS:
            p=w.pairing(b)
            n=len(p['rows'])
            self.assertEqual(opt.form([0]*n,n),(n,)+(0,)*(n-1))
            self.assertEqual(opt.dist((1,)*n,[(n,)+(0,)*(n-1)]),n-1)
            bad=deepcopy(self.raw[w.key(b,'C','A')])
            bad['answer']['picks'][0]=bad['answer']['picks'][1]
            with self.assertRaises(ValueError):
                r.visit(bad)

    def test_anonymous_distance(self):
        for x,y in [([0,0,1,1],[0,0,0,1]),([1,1,1,1],[0,1,2,3]),
                    ([1,0,1,2],[2,3,3,3]),([1,2,3,1],[2,0,2,3])]:
            # Freely rename inputs and outputs. The shortest edit count is the distance.
            edits=min(sum(i!=p[j] for i,j in zip(x,q)) for p in permutations(range(4))
                      for q in permutations(y))
            self.assertEqual(edits,opt.dist(opt.form(x,4),[opt.form(y,4)]))
