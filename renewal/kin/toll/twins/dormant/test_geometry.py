import unittest
from unittest.mock import patch
from . import geometry as geo, probes as p, world as w
from .test_probes import ideal


class TestGeometry(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data=geo.compute(p.compute(ideal()))

    def test_witnesses(self):
        for b in w.SEEDS:
            g=self.data['graphs'][str(b)]
            for direction,rec in g['starts'].items():
                self.assertEqual(len(rec['images']),4)
                for edge,key in rec['images'].items():
                    order=key['example']
                    self.assertEqual(geo.source.rename(order,rec['start']),edge)
                    self.assertEqual(key['ways']*4,g['permutations'])
                    self.assertEqual(key['direction'],w.effect(b,edge))

    def test_geometry_not_label_count(self):
        self.assertEqual([len(q['seeds']) for q in self.data['groups']],[4,5,5])
        for family in self.data['groups']:
            for m in ('W','E','Z','N','L'):
                total=28 if m=='L' else 56
                self.assertEqual(sum(family[z][m]['n'] for z in ('only','without')),total)
        self.assertIn('8193756402',geo.report(self.data))

    def test_no_inference_from_one_witness(self):
        with patch.object(geo.symmetry,'bijections',return_value=iter(['0123456789'])):
            with self.assertRaises(ValueError):
                geo.symmetries(15)


if __name__=='__main__':
    unittest.main()
