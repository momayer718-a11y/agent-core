"""Check alternative implementations, including extinction, repeated paths and exact ties."""
from contextlib import redirect_stdout
from collections import Counter
from fractions import Fraction
from io import StringIO
from itertools import combinations, product, permutations
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import unittest

from . import counterfactual as cf
from . import host, independent, loops, metrics, port, world
from .test_contact import fill,histories


class Statistics(unittest.TestCase):
    def test_null(self):
        for rows in [
            [({0},[4,-2,0,1]), ({0,1},[7,8,9,10])],
            [(set(),[23,-2,0,1]), (set(range(4)),[-7,6,2,0])],
            [({1,3},[1,1,1,1]), ({0},[-10,-10,0,0]), ({0,1,2},[13,2,-1,9])]]:
            ref=metrics.exact_total(rows)
            actual=sum(v[k] for a,v in rows for k in a)
            cases=[sum(map(sum,combination))
                   for combination in product(*(list(combinations(v,len(a))) for a,v in rows))]
            self.assertEqual(ref['denominator'],len(cases))
            self.assertEqual(ref['numerator'],sum(x>=actual for x in cases))
            self.assertEqual(ref['excess'],actual-Fraction(sum(cases),len(cases)))

    def test_all_lamps(self):
        lights=[''.join(v) for v in product('01',repeat=4)]
        for n in (1,2,3):
            for names in permutations('ABCD',n):
                for signs in product((True,False),repeat=n):
                    code=''.join(c if up else c.lower() for c,up in zip(names,signs))
                    if n==2 and sum(signs)==1:
                        with self.assertRaises(ValueError):
                            port.output(code,lights)
                    else:
                        self.assertEqual(set(port.output(code,lights)),independent.decode(code,lights))

    def test_cold(self):
        pairs=(1,2,4,8)
        turn=(2,1,8,4)
        self.assertEqual(loops.orbit(3,pairs,pairs)[1],((3,3),))
        self.assertEqual(loops.orbit(1,pairs,pairs,True)[1],((0,0),))
        self.assertEqual(loops.orbit(1,pairs,turn,True)[1],((1,1),(2,2)))
        self.assertEqual(loops.orbit(1,pairs,turn)[1],loops.orbit(2,pairs,turn)[1])
        self.assertEqual(loops.orbit(1,(3,0,0,0),(0,0,0,0))[1],((0,0),))
        self.assertEqual(loops.emitted(((1,2),(4,8)),[(5,4,6,7),(0,2,1,3)]),{2,3,5,6})
        self.assertEqual(loops.spread(5,(1,2,8,8)),9)

    def test_pulse_neighborhood(self):
        self.assertEqual(len(set(cf.WORDS)),12870)
        source=cf.WORDS[0]
        near=list(cf.adjacent(source))
        self.assertEqual(len(set(near)),64)
        self.assertTrue(all(bin(x ^ source).count('1')==2 and x.bit_count()==8 for x in near))
        checks=cf.pool(cf.WORDS,[source]*4,[10,2,3,4],15)
        self.assertEqual(checks['fired'],849)
        self.assertEqual(checks['conditional'],19*849)

    def test_cross_check_synthetic_run(self):
        h=histories()
        for row in h:
            for k in ('T','F','Tf','Ff','Mf','Ts','Fs','Ms'):
                row[k]=row['M']
        for idle in (True,False):
            with TemporaryDirectory() as name,redirect_stdout(StringIO()):
                folder=Path(name).resolve()
                (folder/'memory.json').write_text(port.dump(h))
                host.dispatch(folder,start=True)
                for _ in range(4):
                    fill(folder,idle)
                    host.dispatch(folder)
                    if host.progress(folder)[1]:
                        break
                first=metrics.report(folder)
                check=independent.metrics(folder)
                self.assertEqual(first['primary']['selected'],check['B']['active'])
                self.assertEqual(first['primary']['right_tail'],check['B']['p'])
                self.assertEqual(first['second']['right_tail'],check['C']['p'])
                self.assertEqual(first['second']['expected'],check['C']['expected'])
                self.assertEqual(first['price']['choices']['4']['methods'],check['cost_comparison']['4'])
                if idle:
                    self.assertEqual(check['B']['active'],[[]]*16)
                    self.assertEqual(check['C']['active'],[[]]*16)
                    self.assertEqual(first['primary']['right_tail'],1.0)
                    self.assertEqual(first['primary']['excess'],0)
