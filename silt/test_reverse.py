import unittest
from canopy import book as upstream
from . import reverse as r


class Direction(unittest.TestCase):
    def roll(self,expr,trial=None):
        return upstream.derive('13-T',{'seq':72,'end':expr,'try':[trial] if trial else [],
                                      'see':1,'reject':0})

    def test_orientation(self):
        actual=self.roll('(x-2*y-4)%5==0')
        self.assertEqual(r.diagnose(actual)['state'],'整图')
        self.assertEqual(r.diagnose(actual)['holes'],(16,16))
        self.assertEqual(r.diagnose(actual)['counts'],(4,18))
        self.assertEqual(len(r.landscapes({'13-T':actual})[3]-set(actual['view']['fruit'])),15)
        with self.assertRaises(ValueError):
            r.landscapes({'13-T':self.roll('(x+2*y-4)%5==0')})

    def test_distinct_cases(self):
        cases=[(None,None,'无'),('x%5==2','(x+3*y)%5==4','只试'),
               ('(x+3*y)%5==4 and x>0',None,'片段'),
               ('(x+3*y)%5==4',None,'整图'),('(x+3*y)%5==2',None,'无')]
        for expr,trial,state in cases:
            self.assertEqual(r.diagnose(self.roll(expr,trial))['state'],state)
