import unittest
from .chronology import visit_times


class Timing(unittest.TestCase):
    def test_observations(self):
        clock=dict(at=40,end=42,duration=1134,id='T')
        times={'a':dict(name='a',id='A',turns=[clock])}
        calls=[dict(id=1),dict(id=2)]
        r={'a':dict(name='a',id='A',turns=[dict(id='T',status='completed',commands=calls)])}
        self.assertEqual(visit_times(times,r,set(),set(),set()),(40,42))
        for seen in [({'A'},set(),set()),(set(),{'T'},set()),(set(),set(),{2})]:
            with self.assertRaises(ValueError):
                visit_times(times,r,*seen)
        clock['duration']=3222
        with self.assertRaises(ValueError):
            visit_times(times,r,set(),set(),set())
