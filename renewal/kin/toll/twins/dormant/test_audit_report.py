import unittest
from . import audit_report, probes, timing, evidence
from .test_probes import ideal


class CheckTiming(unittest.TestCase):
    def test_boundary_is_strictly_over_one_second(self):
        self.assertIsNone(timing.elapsed(1,8,6000))
        self.assertIsNone(timing.elapsed(1,8,8000))
        self.assertEqual(timing.elapsed(1,8,5999),1001)
        self.assertEqual(timing.elapsed(1,8,8001),-1001)
        with self.assertRaises(ValueError):
            timing.elapsed(4,3,0)

    def test_entire_graph_removed_even_for_one_clock(self):
        d=probes.compute(ideal())
        subset=audit_report.subset(d,[1])
        self.assertEqual([subset[k]['n'] for k in 'WENZL'],[52,52,52,52,26])
        self.assertEqual(subset['E']['joint'],52)
        self.assertEqual(subset['Z']['joint'],0)
        self.assertEqual(audit_report.subset(d,[])['E']['joint'],56)

    def test_missing_cold_records_fail(self):
        h=ideal()
        del h['05-01-FX']
        with self.assertRaises(ValueError):
            evidence.early(h)


if __name__=='__main__':
    unittest.main()
