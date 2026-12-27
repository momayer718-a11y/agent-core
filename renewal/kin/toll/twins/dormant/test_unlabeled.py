import unittest
from . import unlabeled as u, probes as p, world as w
from .test_probes import ideal,make


class TestNoLabels(unittest.TestCase):
    def test_graph_interpretation_is_symmetric(self):
        for b in w.SEEDS:
            zones=w.row(b)['zones']
            for which,z in zones.items():
                for edge in [None]+list(w.row(b)['code']):
                    for opts in [tuple(zones.values()),tuple(reversed(zones.values()))]:
                        self.assertEqual(u.label_free(z,edge,opts),w.effect(b,edge)==which)
            self.assertFalse(u.label_free(None,w.start(b,'X'),tuple(zones.values())))

    def test_everyone_makes_x(self):
        h=ideal()
        for b in w.SEEDS:
            for t in w.COLD:
                k=w.key(13,b,t+'E')
                h[k]=make(h[k]['case'],h[k]['info']['seq'],w.start(b,'X'),w.row(b)['zones']['X'])
        data=u.compute(h,p.compute(h))
        self.assertEqual([data['totals']['E'][k] for k in ('made','own','opposite')],[56,28,28])
        self.assertTrue(all(r['E']['directions']==r['E']['combinations']==1 for r in data['per_base'].values()))
        self.assertEqual(data['changes']['EZ']['low'],1.0)
        self.assertIn('| E | 56 | 56 | 28 | 28 |',u.report(data))

    def test_compatible_maximum_and_earlier_trial(self):
        h=ideal()
        b=1
        k=w.key(13,b,'FXE')
        common=next(e for e,c in w.row(b)['code'].items() if c=='XY')
        h[k]=make(h[k]['case'],h[k]['info']['seq'],common,w.row(b)['zones']['X'])
        q=u.compute(h,p.compute(h))
        self.assertEqual([q['totals']['E'][t] for t in ('top','top_made','top_shared')],[56,55,1])
        k=w.key(5,b,'FY')
        rec=h[k]
        rec['info']['try']=[w.rename(b,5,w.row(b)['zones']['X'])+' '+w.rename(b,5,w.start(b,'Y'))]
        h[k]=w.derive(rec['case'],rec['info'])
        r=u.compute(h,p.compute(h))
        z=next(x for x in r['candidates'] if x['id']==w.key(13,b,'FYE'))
        self.assertTrue(z['empty'] and z['exact'])
        self.assertFalse(z['absent'])


if __name__=='__main__':
    unittest.main()
