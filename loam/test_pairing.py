import unittest
from . import pairing as p,world


class Pairing(unittest.TestCase):
    def test_permutations(self):
        a,b,u,v={1,3},{2,4},{1,5},{2,6}
        self.assertEqual(p.compare(a,b,u,v),1)
        self.assertEqual(p.compare(a,b,v,u),-1)
        self.assertEqual(p.compare(a,b,v,u,True),1)
        self.assertEqual(p.compare(a,a,u,v),0)
        self.assertEqual(p.compare(a,b,u,u),0)

    def test_only_footprints(self):
        data={c['id']:{'answer':{'picks':[c['seed']]}} for c in world.schedule()}
        self.assertEqual(len(list(p.examine(data))),192)
        for r in p.examine(data):
            i,j=(s-1 for s in r['pair'])
            self.assertEqual(world.actors(i,r['gen'])[1],world.actors(j,r['gen'])[1])
            self.assertEqual(r['direction'],-1 if r['reverse'] else 1)
