"""Exercise loss, rediscovery, unrelated contacts and terminal prices without real visits."""
import unittest
from . import authorship as au, third as third, world as w, theory as th, readout as ro
from .test_cost import fabricated, action, offer
from .test_children import examples, best


class LastShift(unittest.TestCase):
    def test_disjoint(self):
        t,r=th.CELLS[:2]
        self.assertTrue(third.history(t,r,t,t)['returns'])
        self.assertTrue(third.history(t,r,t,r)['restores'])
        self.assertFalse(third.history(t,r,t,r)['returns'])
        self.assertTrue(third.history(r,r,t,t)['newly'])
        self.assertTrue(third.history(r,t,t,t)['arrived_middle'])
        self.assertTrue(third.history(r,r,r,t)['preserves'])
        self.assertFalse(third.history(t,None,t,t)['restores'])
        self.assertFalse(third.history(None,t,t,t)['whole'])
        self.assertFalse(third.history(None,None,None,t)['preserves'])
        self.assertEqual(third.history(t,None,r,t)['bits'],'1-0')

    def test_prices_only(self):
        x,y=examples()
        z=fabricated(w.wave(3,w.handover(3,y)),best)
        d=third.run(x,y,z)
        self.assertTrue(third.note(d))
        for p in 'PU':
            v=d['metrics'][p]
            self.assertEqual((v['whole'],v['follows_parent'],v['preserves']),(72,72,72))
        self.assertEqual(sum(k['same'] for k in d['pairs']),72)
        for group in d['metrics'].values():
            self.assertEqual(group['summary']['n'],group['summary']['highest'])
        data=au.together(x,y)
        self.assertTrue(au.note(data))
        self.assertTrue(all(q['matched'] and q['possible_in_both'] for q in data['rows']))
        proj=au.project(data,z)
        self.assertTrue(au.later(proj))
        self.assertTrue(all(q['counterfactual']['lost']==0 for q in proj))

    def test_wrong_parent(self):
        def move(c):
            if c['task'][0]=='Z':
                return best(c)
            actual=w.target(c['seed'],c['task'][1])
            opts=ro.parse(c['seed'],2,c['view'])[1]
            z=next(z for z in opts.values() if z!=actual)
            return [],action(c,z)
        x,y=examples(move)
        z=fabricated(w.wave(3,w.handover(3,y)),best)
        d=third.run(x,y,z)
        self.assertTrue(third.note(d))
        for p in 'PU':
            v=d['metrics'][p]
            self.assertEqual((v['returns'],v['restores'],v['preserves']),(72,72,0))
        self.assertEqual(d['metrics']['U']['summary']['highest'],72)
        self.assertLess(d['metrics']['P']['summary']['highest'],72)
        q=au.together(x,y)
        self.assertTrue(all(not r['unique'] or r['category']=='later' for r in q['rows']))
        self.assertTrue(any(r['unique'] for r in q['rows']))
        for r in au.project(q,z):
            if r['unique']:
                self.assertEqual(r['counterfactual']['lost'],216)

    def test_no_inheritance(self):
        def global_only(c):
            if c['task'][0]!='C':
                return offer(c)
            other='Y' if w.layout(c['seed'])['mode']=='X' else 'X'
            return [],action(c,w.target(c['seed'],c['task'][1]),other)
        x=fabricated(w.wave(1),global_only)
        y=fabricated(w.wave(2,w.handover(2,x)),best)
        z=fabricated(w.wave(3,w.handover(3,y)),lambda c:([],None))
        self.assertTrue(third.files(x,y,z))
        q=au.together(x,y)
        self.assertEqual(q['groups']['C']['local'],0)
        self.assertEqual(q['groups']['C']['categories'],{'unrelated':36})
        self.assertTrue(all(r['counterfactual'] is None for r in au.project(q,z)))
        self.assertTrue(au.files(x,y,z))
        y=fabricated(w.wave(2,w.handover(2,x)),lambda c:([],None))
        z=fabricated(w.wave(3,w.handover(3,y)),best)
        self.assertTrue(au.files(x,y))
        self.assertTrue(au.files(x,y,z))
        self.assertEqual(third.run(x,y,z)['metrics']['P']['restores'],0)

    def test_ledger(self):
        for t in th.CELLS:
            for z in th.CELLS:
                expected=0 if z==t else 216
                self.assertEqual(au.hypothetical(z,(t,))['lost'],expected)
