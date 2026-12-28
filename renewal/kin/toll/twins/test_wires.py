import unittest
from . import wires as s
from .test_work import example, make


class Wire(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.h=example()

    def test_bare(self):
        d=s.gather(self.h)
        self.assertEqual(d['groups']['whole']['swaps'],240)
        self.assertEqual(d['groups']['whole']['n'],48)
        self.assertIn('240',s.note(d))

    def test_exchange(self):
        for k,word,full,match in [('13-MO','01378 46',1,True),('04-MF','01236 01',2,False),
                                  ('17-MB','01234 14',1,False),('16-MB','01289 07',0,False)]:
            d=s.inspect(k,make(self.h[k]['case'],word))
            self.assertEqual((d['swaps'],d['actual']['unique_own'],len(d['actual']['allowed'])),(5,match,full))
            self.assertEqual(d['same'],int(full==1))

    def test_no_extra_case(self):
        d=s.inspect('17-MI',make(self.h['17-MI']['case'],'02365 58'))
        self.assertEqual(d['swaps'],0)
        self.assertEqual(len(d['all']),1)
        with self.assertRaisesRegex(ValueError,'no wire'):
            s.inspect('17-MI',self.h['17-MI'])

    def test_empty_is_not_leaders(self):
        d=s.inspect('14-MD',make(self.h['14-MD']['case'],'01579 34'))
        self.assertEqual((d['same'],d['same_leaders']),(2,1))
