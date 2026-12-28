import unittest
from . import intervals as audit


class Boundaries(unittest.TestCase):
    @staticmethod
    def sample(seal,duration,pools=None):
        when=dict(name='k',id='case',turns=[dict(id='t',at=40,end=50,duration=duration)])
        item=dict(name='k',id='case',turns=[dict(id='t',status='completed',commands=[dict(id='q')])])
        return audit.person(when,item,'01-MOV',33,2,seal,*(pools or (set(),set(),set())))

    def test_seal_and_elapsed_are_separate(self):
        self.assertIsNone(self.sample(49,9200))
        q=self.sample(49,334)
        self.assertEqual(q['difference_ms'],9666)
        self.assertEqual(q['reported_ms'],334)
        self.assertEqual(q['elapsed_seconds'],10)
        self.assertEqual(q['seal_before_end_seconds'],1)
        self.assertEqual(self.sample(50,12100)['difference_ms'],-2100)

    def test_no_waiver_of_other_checks(self):
        for seal in [39,51]:
            with self.assertRaises(ValueError):
                self.sample(seal,200)
        for duplicate in [({'case'},set(),set()),(set(),{'t'},set()),(set(),set(),{'q'})]:
            with self.assertRaises(ValueError):
                self.sample(41,200,duplicate)
