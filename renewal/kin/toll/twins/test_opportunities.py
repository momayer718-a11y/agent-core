import unittest

from . import opportunities as op, origins, world as w, readout as rd


class Opportunity(unittest.TestCase):
    def test_all_15876_scores(self):
        n=0
        for b in origins.MAIN:
            table=op.candidates(w.row(b))
            self.assertEqual(len({v['edge'] for v in table}),7)
            self.assertEqual(len({v['wire'] for v in table}),7)
            for v in table:
                self.assertEqual(w.decode(b,1,v['wire']),v['edge'])
                s=w.splice(w.damage(b,'M','O'),v['edge'])
                self.assertEqual(set(v['best']),set(rd.winners(s)))
                for choice in origins.CUTS:
                    self.assertEqual(v['scores'][choice],20+rd.keep(s,choice))
                    n+=1
        self.assertEqual(n,15876)

    def test_more_points_can_leave_you_behind(self):
        rows={q['wire']:q for q in op.candidates(w.row(5))}
        p='01459'
        self.assertEqual(rows['']['scores'][p],26)
        self.assertEqual([key for key,row in rows.items() if row['scores'][p]==27],['24','27','47'])
        self.assertEqual([key for key,row in rows.items() if p in row['best']],['27'])
        self.assertEqual(rows['27']['best'],['01259','01359','01459','01589'])
