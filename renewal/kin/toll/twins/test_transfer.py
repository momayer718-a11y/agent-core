import unittest
from . import transfer as tt, test_work as ex, test_successors as ts, world as w, readout as rd, prediction


class Transplant(unittest.TestCase):
    def test_one_optimum_lost(self):
        h,k=ts.simulated()
        d=tt.gather(h,k)
        p=next(r for r in d['rows'] if r['id']=='13-MO')
        self.assertTrue(p['both_lost'])
        self.assertFalse(p['both_new'])
        self.assertEqual((p['kept']['v'],p['kept']['n'],p['undo']['v'],p['undo']['n']),(28,27,27,27))
        self.assertEqual(d['groups']['all']['n'],108)
        self.assertIn('13-MO',p['id'])
        self.assertIn('撤线',tt.note(d))

    def test_a_previous_error_ties_for_best(self):
        h=ex.example()
        for j,ans in [('05-MB','03584 27'),('05-MO','03589 27')]:
            h[j]=ex.make(h[j]['case'],ans)
        k={c['id']:ex.make(c,prediction.guess(c['view'])['word'])
           for c in w.wave(2,w.handover(2,h))}
        for j in ['05-MBV','05-MOV']:
            k[j]=ex.make(k[j]['case'],rd.render(5,2,'01459'))
        d=tt.gather(h,k)
        a,b=[r for r in d['rows'] if r['id'] in ('05-MB','05-MO')]
        self.assertEqual(a['new'],['01459','01589'])
        self.assertEqual(a['after'],b['after'])
        self.assertTrue(a['new_self'] and b['new_self'] and b['same_promoted'])
        self.assertEqual(a['other_promoted'],['05-MO'])
        self.assertEqual((b['kept']['n'],b['kept']['v']),(26,27))
        self.assertTrue(b['both_new'] and not b['both_lost'])

    def test_no_wire_or_pass(self):
        h,k=ts.simulated()
        key=next(j for j,r in h.items() if r['case']['seed']<=18 and j[4]=='F' and
                 not rd.describe(j,r)['edge'])
        k[key+'V']=ex.make(k[key+'V']['case'],None)
        q=tt.one(key,tt.sc.normalized(h),tt.sc.normalized(k),k)
        self.assertEqual(q['kept']['v'],0)
        self.assertFalse(q['new_v'] or q['both'])
        self.assertEqual(q['bare'],q['after'])
