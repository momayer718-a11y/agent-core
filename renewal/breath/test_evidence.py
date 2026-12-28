"""Synthetic cases for failure, pooling, pairing, and one-step interventions."""
from copy import deepcopy
from itertools import combinations, permutations
from math import isclose
import unittest

from . import cut, metrics as m, verify, world as w


def synthetics(code=None):
    h = {}
    for stage in range(1,6):
        for c in w.rebuild(stage,h):
            ending = code(c) if code else None
            info = {'seq':len(h)+1,'see':1,'try':[],'end':ending,'reject':0}
            h[c['id']] = w.derive(c,info)
    return h


class EvidenceTest(unittest.TestCase):
    def test_non_recurrence_despite_different_actions(self):
        a,b = m.FOUNDERS
        self.assertEqual(m.exact((a,b),(a,b),m.BIG),'direct')
        self.assertEqual(m.exact((b,a),(a,b),m.OUTER),'reverse')
        self.assertEqual(m.exact((a,b),(a,b),m.SMALL),'indistinct')
        self.assertEqual(m.exact((a,b-{120}),(a,b),m.BIG),'neither')
        self.assertEqual(m.exact((a-{0},b),(a,b),m.OUTER),'direct')
        self.assertFalse(m.alignment(1,2,-2)['beyond'])
        self.assertFalse(m.alignment(0,-9,0)['beyond'])
        self.assertFalse(m.alignment(2,-9,0)['beyond'])
        self.assertTrue(m.alignment(-2,-9,8)['beyond'])
        self.assertTrue(m.alignment(-2,-9,8)['first_direction'])
        self.assertFalse(m.alignment(-2,-9,8)['founder_direction'])

    def test_interactions(self):
        x = m.factorial(dict(AA=0,AB=4,BA=2,BB=10,A0=1,B0=4,**{'0A':2,'0B':9}))
        self.assertEqual((x['inner'],x['outer'],x['interaction']),(4,6,4))
        self.assertEqual((x['swapped'],x['both']),(-2,10))
        self.assertEqual((x['inner_alone'],x['outer_alone']),(3,7))

    def test_null_no_history_no_spontaneous_revival(self):
        h = synthetics()
        result = m.report(h)
        self.assertEqual(result['slot_count'],160)
        self.assertEqual(result['passes'],len(h))
        self.assertEqual(result['contrasts']['inner']['pooled'],8)
        self.assertEqual(result['contrasts']['blank']['pooled'],0)
        self.assertEqual(result['contrasts']['blank']['same_view'],8)
        self.assertEqual(result['contrasts']['inner']['exact']['first']['rim'],{'indistinct':8})
        for b in result['blocks']:
            self.assertEqual((b['first_equal_core'],b['first_equal_view']),(1,2))
            self.assertEqual(b['stages'][0]['transmission']['cutoff']['p_same'],1)

    def test_corrupted_routes_are_rejected(self):
        h = synthetics(lambda c:'y%2')
        verify.audit(h)
        for key in ('fruit','order','alias','answer','model'):
            cp = deepcopy(h)
            r = cp['01-1-B']
            if key=='fruit':
                r['view']['fruit'][0]=142
            if key=='order':
                r['info']['seq']=cp['01-1-A']['info']['seq']
            if key=='alias':
                cp['01-2-A']['case']['tags'].remove('B')
            if key=='answer':
                r['answer']['picks'].pop()
            if key=='model':
                r['case']['model']='different'
            with self.subTest(key=key), self.assertRaises(ValueError):
                verify.audit(cp)

    def test_hidden_pair_not_a_new_action(self):
        h = synthetics(lambda c: ('y%6<2 or y==3' if c['block']==2 else
                                    'y<2 or y==3 or y==6 or y==7'))
        result = m.report(h)
        self.assertTrue(any(p['split'] for p in result['extension']['identical_small_pairs']))
        self.assertEqual(result['contrasts']['inner']['same_mask'],8)
        self.assertEqual(result['contrasts']['inner']['above_baseline'],0)

    def test_rain_cutoff_with_all_five_cell_orders(self):
        points = range(5)
        masks = [set(s) for n in range(4) for s in combinations(points,n)]
        orders = list(permutations(points))
        for a,b in combinations(masks,2):
            x = cut.transition(points,a,b,n=2)
            prob = sum(cut.plate(o,a,2)==cut.plate(o,b,2) for o in orders)/len(orders)
            self.assertTrue(isclose(x['p_same_numerator']/x['p_same_denominator'],prob))
            for o in orders[::11]:
                self.assertEqual(cut.transition(o,a,b,n=2)['moved'],len(cut.plate(o,a,2)-cut.plate(o,b,2)))

    def test_all_cuts_on_four_positions(self):
        domain = range(4)
        masks = [set(s) for n in range(3) for s in combinations(domain,n)]
        for a,b in combinations(masks,2):
            diff = a^b
            for order in permutations(domain):
                z = cut.minimal(order,a,b,2)
                merge = set(z['clear_to_merge'])
                keep = set(z['keep_for_A']+z['keep_for_B'])
                orig = [cut.plate(order,x,2) for x in (a,b)]
                for n in range(len(diff)+1):
                    for subset in combinations(diff,n):
                        clears = set(subset)
                        after = [cut.plate(order,x-clears,2) for x in (a,b)]
                        self.assertEqual(after[0]==after[1],merge<=clears)
                        self.assertEqual(orig==after,not (keep&clears))

    def test_complete_silence_and_split_outside_reference(self):
        baseline = (set(),{120,121,122})
        chosen = ({120},{121,119})
        self.assertEqual(m.same_places(chosen,baseline),dict(
            same=1,reverse=1,lost=1,new=1,net=0,original=3))
        self.assertEqual(m.same_places(baseline,baseline)['same'],3)
        self.assertEqual(m.same_places(baseline,baseline[::-1])['net'],-3)
        self.assertEqual(m.same_places((set(),set()),baseline)['lost'],3)

    def test_common_rows_without_or_with_a_signal(self):
        from . import common as c
        for j in range(1,6):
            for obj,expected in [([set()],(1,252)),([m.BASE],(252 if j%2 else 1,1))]:
                y=c.rank(obj,j)
                self.assertEqual((y['rank'],y['tied']),expected)
        for z in c.report(synthetics()).values():
            self.assertEqual(z['action']['pooled']['rank'],1)
            self.assertEqual(z['action']['pooled']['tied'],252)
        score = c.rank([m.SMALL-m.BASE]*2,5)
        self.assertEqual(score['winners'],[[0,1,3,6,7]])

    def test_relation_with_changed_shared_rows(self):
        from . import relation as rel
        initial = ({100,120},{100})
        changed = ({110,120},{110})
        for pair,kind in [(changed,'direct'),(changed[::-1],'reverse'),(({110,120},{111}),'neither')]:
            result=rel.compare(pair,initial,m.OUTER)
            self.assertEqual((result['relation'],result['pair']),(kind,'neither'))
        self.assertEqual(rel.compare(changed,({110},{110}),m.OUTER)['relation'],'indistinct')
        self.assertIn('不可辨认',rel.table(synthetics()))
