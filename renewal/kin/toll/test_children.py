"""Make the complete positive and negative chains in memory before any actual child."""
import unittest
from . import second as s, world as w, readout as ro, theory as th
from .test_cost import action,fabricated,offer


def best(c):
    b=c['seed']
    t=c['task']
    if t in ('ZX','ZY'):
        z=ro.parse(b,2,c['view'])[1]['12']
    elif t=='ZH':
        z=w.layout(b)['ref']
    else:
        z=w.target(b,t[1])
    return [],action(c,z)


def examples(policy=best):
    first=fabricated(w.wave(1),offer)
    second=fabricated(w.wave(2,w.handover(2,first)),policy)
    return first,second


class Counterfactuals(unittest.TestCase):
    def test_chain(self):
        h1,h2=examples()
        d=s.run(h1,h2)
        self.assertTrue(s.note(d))
        for t in 'KOC':
            x=d['stats'][t]
            self.assertEqual([x[v] for v in ['paid','at_target','opportunity','changed','chain',
                                              'verified_chain','strict_two','both_best']],[36]*8)
        self.assertEqual(sum(q['twins'] for q in d['controls']),18)
        self.assertEqual(d['metrics']['ZX']['summary']['by12'],18)
        self.assertEqual(d['metrics']['ZB']['B']['exact'],18)
        self.assertEqual(d['metrics']['ZB']['A']['exact'],0)
        self.assertEqual(d['metrics']['C']['target']['exact'],36)
        self.assertEqual(d['metrics']['实际交接']['target']['n'],252)
        self.assertEqual(d['metrics']['预置对照']['previous']['n'],0)
        self.assertEqual(d['metrics']['预置对照']['target']['n'],36)

    def test_skipped_control(self):
        h1,h2=examples(lambda c:([],None) if c['task'] in ('ZH','ZY') else best(c))
        d=s.run(h1,h2)
        s.note(d)
        self.assertEqual(d['stats']['K']['chain'],0)
        self.assertEqual(d['stats']['C']['chain'],36)
        self.assertEqual(d['stats']['C']['two_controls'],0)
        self.assertEqual(d['stats']['C']['strict_two'],0)
        self.assertEqual(sum(q['either_skip'] for q in d['controls']),18)

    def test_same_panel_other_outcome(self):
        def pick(c):
            z=ro.parse(c['seed'],2,c['view'])[1]['34' if c['task']=='ZY' else '12']
            return [],action(c,z)
        h1,h2=examples(pick)
        d=s.run(h1,h2)
        s.note(d)
        self.assertEqual(sum(q['output'] for q in d['controls']),18)
        self.assertEqual(sum(q['twins_both_top'] for q in d['controls']),18)
        self.assertGreaterEqual(sum(x['different']>1 for x in d['repeated']),18)
        self.assertEqual(d['metrics']['全体']['summary']['by12'],324)
        self.assertEqual(d['metrics']['全体']['summary']['forms']['34'],18)
        self.assertEqual(d['metrics']['实际交接']['target']['beyond'],0)

    def test_unrelated_and_skip(self):
        for mode in ['all_empty','empty_child']:
            h1=fabricated(w.wave(1),offer if mode=='empty_child' else lambda c:([],None))
            h2=fabricated(w.wave(2,w.handover(2,h1)),lambda c:([],None))
            d=s.run(h1,h2)
            s.note(d)
            self.assertEqual(d['metrics']['实际交接']['previous']['actions'],0)
            self.assertEqual(d['metrics']['实际交接']['target']['exact'],0)
            self.assertEqual(d['metrics']['全体']['summary']['skip'],342)
            self.assertTrue(all(not q['chain'] for q in d['contrasts']))

    def test_all_templates(self):
        for g in (2,3):
            alphabet=w.ABC[g]
            for b in (2,15):
                anchors=w.layout(b)['names'][g]
                for m in th.all_matchings():
                    v=dict(letters=alphabet,contacts=w.print_edges(m,anchors))
                    edges,choices,z=ro.parse(b,g,v)
                    self.assertEqual(edges,m)
                    self.assertEqual(set(choices.values()),set(th.candidates(m)))
                    free=sorted(set(alphabet)-set(''.join(v['contacts'])))
                    for step,r in choices.items():
                        left=set(w.displayed(b,g,r))
                        side=left if free[0] in left else set(alphabet)-left
                        self.assertEqual(side,{free[0]}|set(''.join(v['contacts'][int(ch)-1] for ch in step)))
                    self.assertEqual(z,w.side(anchors.index(ch) for ch in alphabet[:5]))
