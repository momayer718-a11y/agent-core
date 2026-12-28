"""Checks of public comparisons and the narrow error classification."""
import unittest
from copy import deepcopy
from . import findings as f,test_afterlight as test,metrics as m,world as w,review


class Comparisons(unittest.TestCase):
    def test_stitched(self):
        for a in w.STAGES:
            h=test.fixture(a)
            result=f.summarize([f.clock(h,b) for b in w.seeds(a)])
            expected=m.results(h,a)['totals']
            for k,v in expected.items():
                for j,x in v.items():
                    if j!='probe_aligned':
                        self.assertEqual(result['branches'][k][j],x)
            self.assertEqual(sum(result['natural_KD'].values()),18)
            self.assertEqual(result['forced_KD']['both'],0)

    def test_intervention_stays_external(self):
        h=test.fixture()
        full=m.results(h,1)
        for b in w.seeds(1):
            key=w.key(4,b,'B')
            old=h[key]
            h[key]=w.derive(old['case'],{**old['info'],'end':None})
            self.assertEqual(f.clock(h,b)['probe']['dose_if_removed'],0)
            self.assertFalse(f.clock(h,b)['probe']['without']['same_landing'])
        for before,after in zip(full['rows'],m.results(h,1)['rows'],strict=True):
            self.assertEqual(before['paths'],after['paths'])

    def test_only_the_reported_error(self):
        gate='/example'
        path=gate+'/visitor'
        doubled=path+'/visitor'
        shell='/bin/zsh -lc "python3 -B '+doubled+" bend 'wvaas'"+'"'
        bad=dict(lab=True,clipped=False,status='failed',exit=2,id='a',command=shell,
                 output="/example/Python: can't open file '"+doubled+"': [Errno 20] Not a directory\n")
        good=dict(bad,id='b',command=shell.replace(doubled,path),output='',exit=0,status='completed')
        sample=dict(name='visitor',turns=[dict(commands=[{},bad,good,{},{}])])
        copy=deepcopy(sample)
        isolated,name=review.same_gate_failure('02-09-S',sample,gate)
        self.assertEqual(sample,copy)
        self.assertNotEqual(isolated,copy)
        self.assertEqual(name,'a')
        self.assertRaises(ValueError,review.same_gate_failure,'02-09-K',sample,gate)
        for index,patch in [(1,dict(lab=False)),(1,dict(output='')),(1,dict(exit=0)),(2,dict(exit=2)),
            (2,dict(command=shell.replace('wvaas','iu'))),(1,dict(command=shell.replace('visitor','other')))]:
            altered=deepcopy(sample)
            altered['turns'][0]['commands'][index].update(patch)
            self.assertRaises(ValueError,review.same_gate_failure,'02-09-S',altered,gate)
