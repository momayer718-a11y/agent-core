import unittest
from . import readout as rd, probes, world as w
from .test_probes import ideal


class TestReadout(unittest.TestCase):
    def test_compatible_path(self):
        for b in w.SEEDS:
            q=rd.path(b)
            self.assertEqual(q['path'][0]+q['path'][-1],q['edge'])
            self.assertEqual(len(q['path']),2 if q['direct'] else 4)
            g=w.row(b)
            for u,v in zip(q['path'],q['path'][1:]):
                self.assertIn(''.join(sorted((u,v))),g['red']+g['blue'])

    def test_complete_and_no_entries(self):
        d=rd.compute(probes.compute(ideal()))
        self.assertEqual(d['summary']['E']['all']['carries_choice'],56)
        self.assertEqual(d['summary']['Z']['all']['blank'],56)
        self.assertEqual(d['base']['2']['sets']['39']['n'],4)
        self.assertEqual(len(d['rows']),252)
        self.assertIn('没有第十四代来访者',rd.report(d))


if __name__=='__main__':
    unittest.main()
