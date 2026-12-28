"""Check the opportunity frontier separately using equivalence masks."""
import unittest
from . import minimum as m, independent as alt, world as w
from .test_cost import fabricated,offer


class Front(unittest.TestCase):
    def test_menu(self):
        predicted=m.gather()
        self.assertEqual(predicted['price']['O'],predicted['price']['K'])
        self.assertEqual(predicted['price']['K']['own'],{2:35,0:1})
        self.assertEqual(predicted['price']['C']['own'],{1:36})
        self.assertEqual(predicted['price']['K']['W'][0],7)
        self.assertEqual(sum(len(m.options(b,code)) for b in w.SEEDS for code in w.BLOCKS),45360)
        for case in predicted['rows']:
            b=int(case['id'][:2])
            lay=w.layout(b)
            targets=[w.target(b,case['arm']),w.target(b,'A' if case['arm']=='B' else 'B'),
                     lay['alternative'],lay['ref']]
            for name,target in zip(m.TARGETS,targets,strict=True):
                v=case[name]
                expr=v['witness'].split()
                actual=alt.canonical(lay['names'][1].index(a) for a in expr[0])
                edges=(alt.emit(actual,lay['rotors'][1]) if len(expr)==1 or expr[1]==lay['mode']
                       else alt.links(lay['base']))
                self.assertIn(alt.canonical(target),alt.candidates(edges))
                self.assertEqual(v['minimum']==0,v['compatible_best']>0)

    def test_chosen(self):
        q=m.gather(fabricated(w.wave(1),offer))
        self.assertTrue(m.note(q))
        selected=[r['own'] for r in q['rows'] if r['t']=='K']
        self.assertEqual(sum(r['dominated'] for r in selected),1)
        self.assertEqual(sum(r['least'] for r in selected),35)
        self.assertTrue(m.files(fabricated(w.wave(1),lambda c:([],None))))
