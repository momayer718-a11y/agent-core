from copy import deepcopy
import unittest

from . import paired_links as compare, test_successors as fixtures, test_work as examples


class PairedLinks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.h,cls.k=fixtures.simulated(True)
        cls.initial=compare.gather(cls.h,cls.k)

    def test_equal_solution_different_returns(self):
        a=self.initial['groups']
        self.assertEqual(a['same']['differences'],[0])
        self.assertEqual(a['alternate']['differences'],[70])
        self.assertEqual(a['all']['visits'],90)
        self.assertEqual(a['all']['devices'],15)
        self.assertEqual(a['all']['partition'],90)
        self.assertTrue(compare.note(self.initial).endswith('\n'))

    def test_complement(self):
        k=self.k.copy()
        row=self.initial['rows'][0]
        key=row['v']
        other=''.join(c for c in k[key]['view']['letters'] if c not in row['v_raw'])
        k[key]=examples.make(k[key]['case'],other)
        d=compare.gather(self.h,k)['groups']['all']
        self.assertEqual((d['literal'],d['partition'],d['unanimous']),(89,90,15))

    def test_one_missing_device_counts_once(self):
        k=self.k.copy()
        key=self.initial['rows'][0]['device']
        k[key]=examples.make(k[key]['case'],None)
        d=compare.gather(self.h,k)['groups']['all']
        self.assertEqual((d['v_top'],d['device_top'],d['partition'],d['unanimous']),(90,14,84,14))
        k.pop(key)
        with self.assertRaisesRegex(ValueError,'incomplete'):
            compare.gather(self.h,k)

    def test_no_evidence_from_two_passes(self):
        k=self.k.copy()
        row=self.initial['rows'][0]
        for key in (row['v'],row['device']):
            k[key]=examples.make(k[key]['case'],None)
        d=compare.gather(self.h,k)
        self.assertFalse(d['rows'][0]['partition'])
        self.assertFalse(d['rows'][0]['literal'])

    def test_disturbed_link(self):
        row=next(q for q in self.initial['rows'] if not q['identical'])
        k=deepcopy(self.k)
        k[row['v']]['view']['blue']=k[row['device']]['view']['blue']
        with self.assertRaisesRegex(ValueError,'wrong link'):
            compare.gather(self.h,k)
