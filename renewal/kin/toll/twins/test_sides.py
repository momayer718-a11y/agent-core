from copy import deepcopy
import unittest
from . import sides, test_successors as demo, test_work as ex, readout as rd, world as w


class HiddenSide(unittest.TestCase):
    def test_full_split_does_not_imply_more_visitors_agree(self):
        h,k=demo.simulated()
        for j in [j for j in k if j.startswith('11-') and j.endswith('N')]:
            z=w.row(11)['old' if j[3]=='R' else 'novel']
            k[j]=ex.make(k[j]['case'],rd.render(11,2,z))
        q=sides.gather(h,k)
        self.assertEqual(q['basic'],dict(XY=1,same=17))
        self.assertEqual(q['pairs']['allN']['XY'],3)
        self.assertEqual(q['pairs']['allN']['n'],54)
        self.assertEqual(q['panels'][10]['added'],'mixed')
        self.assertIn('11-RBN',sides.note(q))
        k['11-MON']=ex.make(k['11-MON']['case'],None)
        self.assertEqual(sides.gather(h,k)['panels'][10]['basic'],'mixed')

    def test_extra_views_use_exact_text(self):
        h,k=demo.simulated()
        bad=deepcopy(k)
        bad['11-RFV']['view']['red'].reverse()
        with self.assertRaisesRegex(ValueError,'unequal panels'):
            sides.gather(h,bad)
        self.assertEqual(sides.direction(['Y']*3,['X']*3),'YX')
        self.assertEqual(sides.direction(['other'],['other']),'mixed')
