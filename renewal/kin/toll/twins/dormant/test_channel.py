"""Compare mirror crossings without silently counting empty outputs as copied wires."""
import unittest
from . import channel as ch, world as w
from .test_dormant import replay_fixture


class TestChannel(unittest.TestCase):
    def test_literal_copy(self):
        h=replay_fixture(lambda g,b,t:w.start(b,t[1]))
        d=ch.compute(h)
        for a in 'FP':
            for key in ('copy','function'):
                v=d['all']['comparison'][a][key]
                self.assertEqual((v['own'],v['swap'],v['pairs']),(336,0,168))
            self.assertEqual(d['all']['comparison'][a]['occupancy']['pairs'],0)
            self.assertEqual(sum(map(sum,d[a]['transitions'])),336)
        self.assertEqual(d['all']['direct']['copy']['both'],336)

    def test_empty(self):
        h=replay_fixture(lambda g,b,t:None)
        d=ch.compute(h)
        for a in 'FP':
            self.assertEqual(d[a]['transitions'][0][0],308)
            self.assertEqual(d[a]['total']['copy'],0)
            self.assertEqual(d['later']['comparison'][a]['copy']['pairs'],0)
            self.assertEqual(d['one']['comparison'][a]['copy']['ties'],14)

    def test_occupancy(self):
        h=replay_fixture(lambda g,b,t:w.start(b,t[1]) if t[1]=='X' else None)
        d=ch.compute(h,3)
        for a in 'FP':
            occ=d['later']['comparison'][a]['occupancy']
            self.assertEqual((occ['pairs'],occ['opportunities'],occ['own'],occ['swap']),(28,56,56,0))
            sound=d['later']['comparison'][a]['copy']
            self.assertEqual((sound['pairs'],sound['own'],sound['opportunities']),(28,28,28))

    def test_inverted_pair(self):
        h=replay_fixture(lambda g,b,t:w.start(b,'Y' if t[1]=='X' else 'X'))
        d=ch.compute(h,2)
        first=d['one']['comparison']['F']['function']
        second=d['later']['comparison']['F']['function']
        self.assertEqual((first['own'],first['swap'],second['own'],second['swap']),(0,28,28,0))


if __name__=='__main__':
    unittest.main()
