"""Check observable strings, reversal, trials, spacing and the zero-reward condition."""
import unittest
from . import prefix as p, world as w


class Prefix(unittest.TestCase):
    def test_signals(self):
        self.assertEqual(p.baseline(),{'different':2835,'same':1890})
        self.assertEqual(p.templates(['LR','MT','NP','QS'],w.ABC[2]),('LRMTN','LRMTN','LRMTU'))
        self.assertEqual(p.templates(['LV','MQ','RS','TU'],w.ABC[2]),('LVMQR','LVMQN','LVMQN'))

    def test_treatment(self):
        view=dict(task='room',contacts=['01','23','45','67'],points=0,letters=w.ABC[3])
        case=dict(id='01-CAU',view=view,seed=1,gen=3,task='CAU',model=w.model(1,3))
        def read(expr,price=0):
            info=dict(seq=1,see=1,reject=0,end=expr,**{'try':['01234']})
            return p.describe(case['id'],w.derive(case|{'view':view|{'points':price}},info))
        a=read('01234')
        self.assertTrue(a['literal'] and a['equivalent'] and a['tried'] and not a['paid'])
        self.assertTrue(read('01234',1)['paid'])
        b=read('98765')
        self.assertTrue(b['equivalent'] and not b['literal'] and b['only_tried'])
        self.assertFalse(read('01238')['equivalent'])
        self.assertTrue(read('01238')['solved'])
        self.assertTrue(read(None)['skip'])
        self.assertFalse(read(None)['paid'])
