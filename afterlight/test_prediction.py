"""Test complete matches, a rejected history and agreement after an upstream miss."""
from unittest import TestCase
from . import forecast,prediction_check
from .relay.test_relay import fixture


class Prediction(TestCase):
    def test_agree(self):
        h=fixture('first')
        table=prediction_check.compare(h)
        self.assertEqual(table['frozen'],['02-60-K','02-63-D','02-64-D','02-66-D'])
        self.assertEqual(table['twice'],table['frozen'])
        self.assertEqual(table['all']['exact'],162)
        self.assertEqual(len(table['complete']),18)
        self.assertEqual([p['n'] for p in table['phase']],[18,72,72])

    def test_refusal_and_missing(self):
        h=fixture('stop')
        q=prediction_check.compare(h)
        self.assertFalse(q['twice'])
        self.assertEqual(q['all']['position'],0)
        self.assertEqual(q['all']['exact'],0)
        h.pop('01-55-O')
        self.assertRaises(ValueError,prediction_check.compare,h)

    def test_local_vs_upstream(self):
        h=fixture('hit')
        q=prediction_check.compare(h)
        self.assertTrue(any(r['on_screen'] and not r['exact'] for r in q['rows']))
        self.assertTrue(any(r['position'] and not r['seen'] for r in q['rows']))
        self.assertEqual(q['frozen'],forecast.paths()['twice'])
