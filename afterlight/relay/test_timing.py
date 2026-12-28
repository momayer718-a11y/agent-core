"""No real actors. Exercise the extra audit that runs only after the final shift."""
from pathlib import Path
import unittest
from unittest.mock import patch
from . import time_review as review,world as w


class TimeReview(unittest.TestCase):
    def test_compare_code(self):
        source=(w.HERE/'timing.py').read_text()
        corrected=(w.HERE/'time_review.py').read_text()
        self.assertEqual(source.replace("timing as prior","timing as history_clock")
                               .replace("summary=prior.check","summary=history_clock.check"),corrected)

    def test_nonoverlap(self):
        roots=[Path('unused')/str(i) for i in range(4)]
        payload={}
        allocated=[]
        for i,n in enumerate([288,288,54,162]):
            r=roots[i]
            table={}
            for j in range(n):
                index=len(allocated)
                k=f'synthetic-{index}'
                allocated.append(k)
                t=10*index+1
                turn=dict(id='turn-'+k,at=t,end=t+1,duration=1000)
                table[k]=dict(name=k,id=k,turns=[turn])
                for label in ('one','two'):
                    payload[r/'visits'/label/(k+'.json')]=dict(name=k,id=k,turns=[
                        dict(id='turn-'+k,status='completed',commands=[dict(id='op-'+k)])])
            for label in ('one','two'):
                payload[r/'audit'/(label+'times.json')]=table
        plan=dict(reserved=allocated[:630],names=allocated[630:])
        keys=[w.key(g,b,t) for g in (1,2,3) for b,t in w.order(g)]
        for key,name in zip(keys,plan['names'],strict=True):
            payload[roots[-1]/'sealed'/key]=dict(name=name)
        prior=dict(total_distinct=630,strictly_separated_boundaries=8)
        with patch.object(review.history_clock,'check',return_value=prior), \
             patch.object(review,'read',side_effect=payload.__getitem__), \
             patch.object(review.station,'verify',return_value=plan), \
             patch.object(review.primary,'retry_pairs',return_value=[]):
            result=review.check(roots)
            self.assertEqual(result['strictly_separated_boundaries'],11)
            self.assertEqual(result['total_distinct'],792)
            self.assertEqual(result['relay_duration_exceptions'],[])
            table[allocated[648]]['turns'][0]['at']=6301
            self.assertRaises(ValueError,review.check,roots)
