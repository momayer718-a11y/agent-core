"""Observer-only regression tests for a failed shell operation and control checks."""
from copy import deepcopy
import unittest

from . import audit, verify, world as w


class Checks(unittest.TestCase):
    def test_failure_must_be_matched_to_person_and_retry(self):
        expr = 'y<2 or y==3 or y==6 or y==7'
        pro = 'python3 -B /gate/v12340 try '
        bad = dict(command="/bin/zsh -lc '"+pro+expr+"'", status='failed', exit=1,
                   output='zsh:1: no such file or directory: 2\n', lab=True, clipped=False)
        ok = dict(command='/bin/zsh -lc "'+pro+"'"+expr+"'\"", status='completed', exit=0,
                  lab=True, clipped=False)
        value = dict(name='v12340',turns=[dict(commands=[bad,ok])])
        saved = deepcopy(value)
        inspected,n = audit.input_failure(value, '/gate', '01-2-3L')
        self.assertEqual(value, saved)
        self.assertEqual((n, inspected['turns'][0]['commands']), (1,[ok]))
        self.assertEqual(audit.input_failure(value,'/gate','01-2-3U')[1], 0)
        self.assertEqual(audit.input_failure(value,'/other','01-2-3L')[1], 0)
        for index, patch in ((0,dict(output='different')), (0,dict(lab=False)),
                             (1,dict(exit=1)), (1,dict(command=ok['command'].replace('y<2','y<3')))):
            v = deepcopy(value)
            v['turns'][0]['commands'][index].update(patch)
            self.assertEqual(audit.input_failure(v,'/gate','01-2-3L')[1], 0)

    def test_alternate_calculation_is_writable_and_exact(self):
        f = set(w.origin()[0])
        for y in (set(), set(range(50)), {58,59,69,76,78,80}):
            for b in w.BLOCKS:
                v = {'answer': {'picks': sorted(y)}, 'view': {'fruit':sorted(f)}}
                order = w.shuffle_order(b, 1)
                self.assertEqual(verify.transfer(v, order), w.alter(y, f, order))
                self.assertEqual(verify.transfer(v, None), y)

    def test_correct_detection_after_merge(self):
        h = {}
        for g in range(1, 5):
            for c in w.wave(g,h):
                h[c['id']] = w.derive(c, {'seq':len(h)+1, 'end':None, 'try':[], 'reject':0,'see':1})
        routes = verify.audit(h)
        self.assertEqual(len(routes),48)
        self.assertFalse(verify.readout(routes,1).passes())
        h['01-2-3L']['view']['fruit'][0] = 101
        with self.assertRaises(ValueError):
            verify.audit(h)
