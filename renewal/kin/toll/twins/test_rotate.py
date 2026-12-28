import unittest

from . import rotate as r, test_successors as ex, test_work as demo


class Reassignment(unittest.TestCase):
    def test_all_counts_and_tight_bounds(self):
        for a in range(7):
            left=tuple(i<a for i in range(6))
            for b in range(7):
                good=tuple(i<b for i in range(6))
                q=r.sweep(left,good)
                self.assertEqual(q['high'],q['observed'])
                self.assertEqual(q['low'],r.sweep(left,good[::-1])['observed'])
                self.assertEqual(sum(q['counts'].values()),720)
                self.assertEqual(q['sixths'],a*b)
        with self.assertRaises(ValueError):
            r.sweep((True,),(False,))

    def test_count_can_survive_without_a_specific_winner(self):
        q=r.sweep((True,)*4+(False,)*2,(True,)*4+(False,)*2)
        self.assertEqual([q[k] for k in ('low','high','fixed')],[2,4,0])
        self.assertEqual(q['counts'],{'2':288,'3':384,'4':48})

    def test_reassigned_match_and_failed_control(self):
        h,k=ex.simulated()
        def one():
            rows=r.gather(h,k)
            self.assertEqual(len(rows),24)
            return next(q['blocks'][12] for q in rows if q['kind']=='lock' and
                        q['goal']=='Y' and q['top'] and q['arms']=='FO')
        self.assertEqual(one()['b'],6)
        k['13-RBN']=demo.make(k['13-RBN']['case'],'ABDGH')
        q=one()
        self.assertEqual(q['b'],5)
        self.assertEqual(q['fixed'],0)
        self.assertIn('13-MO',q['actual'])
        k['13-RBN']=demo.make(k['13-RBN']['case'],None)
        self.assertEqual(one()['b'],5)

    def test_without_a_new_wire(self):
        h,k=ex.simulated(True)
        data=r.gather(h,k)
        self.assertFalse(any(row['opportunities'] for row in data if row['kind']=='bare'))
        self.assertIn('720',r.note(data))
        h,k=ex.simulated()
        k.pop('13-RFN')
        with self.assertRaises(ValueError):
            r.gather(h,k)
