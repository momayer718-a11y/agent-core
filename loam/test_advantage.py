from unittest import TestCase
from . import advantage,book


def artificial(middle):
    h={}
    for k,c in book.CASES.items():
        if c['seed']!=16:
            continue
        e=middle if c['gen']==1 else 'x<5'
        log={'seq':len(h)+1,'end':e,'see':1,'reject':0,'try':['1','x<5']}
        h[k]=book.derive(k,log,h)
    return h


class LocalIntervention(TestCase):
    def test_first_step_and_controls(self):
        h=artificial('x>=5')
        for a in 'PDSR':
            v=advantage.measure('17-'+a+'1',h)
            self.assertEqual(v['gain'],{'P':1,'D':-1,'S':0,'R':0}[a]*v['changed'])
            self.assertLessEqual(v['missed']+v['actual'],v['ceiling'])
            self.assertEqual(v['founder']-v['erased'],v['gain']*11)
        for a in 'SR':
            for g in range(1,5):
                self.assertEqual(advantage.measure(f'17-{a}{g}',h)['changed'],0)

    def test_previous_action_can_hurt(self):
        far,near,none=(artificial(e) for e in ('x>=5','x<5',None))
        self.assertLess(advantage.measure('17-P2',far)['gain'],0)
        self.assertGreater(advantage.measure('17-P2',near)['gain'],0)
        self.assertGreater(advantage.measure('17-D2',far)['gain'],0)
        self.assertLess(advantage.measure('17-D2',near)['gain'],0)
        self.assertEqual(advantage.measure('17-D2',none)['gain'],0)
        self.assertFalse(advantage.measure('17-P2',far)['hidden'])

    def test_count_overlarge_trials_only_as_history(self):
        z=advantage.measure('17-R1',artificial(None))
        self.assertEqual(z['missed'],500)
        self.assertEqual(z['founder'],500)
        self.assertEqual(z['actual'],0)
        self.assertEqual(z['erased'],500)
