"""Synthetic cases for the identity, cost and counterfactual calculations."""
import json
import unittest

from . import world as w,recognition,twoviews,price,circuits,reference
from .surface import dump
from .test_afterlight import fixture


class Tests(unittest.TestCase):
    def test_new_name(self):
        self.assertEqual(json.loads(dump(recognition.structural())),
                         json.loads((w.HERE/'recognition.json').read_text()))

    def test_reference(self):
        self.assertEqual(json.loads(dump([reference.predict(i) for i in w.STAGES])),
                         json.loads((w.HERE/'reference.json').read_text()))

    def test_price(self):
        v=price.report()
        self.assertEqual(json.loads(dump(v)),json.loads((w.HERE/'price.json').read_text()))
        self.assertEqual(v['summary']['K'][0],{0:36})
        self.assertEqual(v['summary']['D'][1],{2:36})
        self.assertEqual(sum(v['summary']['S'][0].values()),36)

    def test_twoviews(self):
        v=twoviews.report()
        self.assertEqual(json.loads(dump(v)),json.loads((w.HERE/'twoviews.json').read_text()))
        self.assertEqual(v['possible'],16)
        self.assertEqual(v['summary']['on_sight'],{9:20,12:16})

    def test_cycles(self):
        self.assertEqual(circuits.find([1,2,0,5,6,3,1]),[(0,1,2),(3,5)])
        self.assertEqual(circuits.find([0]*7),[(0,)])
        self.assertEqual(circuits.find([1,0,3,4,5,6,2]),[(0,1),(2,3,4,5,6)])
        self.assertRaises(ValueError,circuits.find,[0,1,2,3,4,5,7])
        self.assertRaises(ValueError,circuits.find,[0,0])
        h=fixture()
        group=circuits.group(1,h)
        self.assertEqual(len(group),72)
        for k,r in circuits.summarize(group).items():
            if k in 'KD':
                self.assertEqual(r['through_one'],0)
            if k=='B':
                self.assertEqual(r['fixed'],{0:18})
                self.assertEqual(r['long'],0)
