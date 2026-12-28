import json
import unittest
from itertools import product

from . import catalog as c, catalog_check as alt, draw, optimum as opt


class Catalog(unittest.TestCase):
    def test_ties(self):
        for cells in product((0,1,2),repeat=4):
            matrix=[cells[:2],cells[2:]]
            shapes,n=c.histograms(matrix)
            self.assertEqual(shapes,alt.resolve(matrix))
            self.assertEqual(n,opt.free(matrix)['ways'])

    def test_packet_consistency(self):
        x,y,z=(3,3,1,0,0,0,0),(4,2,1,0,0,0,0),(4,1,1,1,0,0,0)
        a=c.ordered(x,y)
        b=c.ordered(z,x)
        self.assertEqual(c.distance(a),1)
        self.assertEqual(c.distance(b),2)
        self.assertEqual(c.ordered(y,x),a)
        split={'25':dict(pairs=[a],distances=[1]),'16':dict(pairs=[b],distances=[2])}
        together={'25':dict(pairs=[a,b],distances=[1,2])}
        rows=[dict(key=(1,2,3,i),moves=m) for i,m in enumerate([split,together,together])]
        result=c.query(rows,[a,b,a])
        for item in result['hits'].values():
            self.assertEqual((item['n'],item['g']),(2,1))
            self.assertNotIn('1',item['witness'])

    def test_ledger(self):
        d=json.loads((draw.HERE/'catalog.json').read_text())
        self.assertEqual(alt.check_results(d['directory'],d['records']),88)
        self.assertEqual(d['universal'],['56','57','67'])
        r=d['records']
        self.assertEqual(r['07-AB']['hits']['gap_any']['n'],50)
        self.assertEqual(r['07-AB']['hits']['shapes_any']['n'],1)
        self.assertEqual(r['joint-AB']['hits']['gap_fixed']['n'],4)
        self.assertEqual(r['joint-AB']['hits']['gap_any']['n'],15)
        self.assertEqual(r['joint-AB']['hits']['shapes_any']['n'],1)
        self.assertEqual(sum(r[f'{i:02}-XY']['hits']['shapes_any']['n']>0 for i in range(1,11)),7)
