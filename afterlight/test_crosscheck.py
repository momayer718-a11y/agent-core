"""A separate reader has to detect edits even if the public JSON has not changed."""
import tempfile
import unittest
from pathlib import Path
from . import crosscheck as other, metrics, pages, world as w
from .test_afterlight import fixture


class Reader(unittest.TestCase):
    def test_every_address(self):
        for i,act in enumerate(w.ACTIONS):
            for e in w.STATES:
                self.assertEqual(other.reward(i,e),w.dose(act,e))
            for b in (1,12,25,36,37,54):
                for k in w.BRANCHES:
                    self.assertEqual(other.transport(b,i,k),w.transmit(b,act,k))

    def test_two_panels(self):
        with tempfile.TemporaryDirectory() as td:
            directory=Path(td)
            for i in (1,2):
                h=fixture(i)
                for k,r in h.items():
                    (directory/(k+'.md')).write_text(pages.page(r))
                alt=other.summarize(other.parse(i,folder=directory))
                self.assertEqual(alt['overall']['maxed'],288)
                totals=metrics.results(h,i)['totals']
                for k,data in alt['events'].items():
                    for key,value in data.items():
                        self.assertEqual(totals[k][key],value)
                item=next(iter(h))
                path=directory/(item+'.md')
                text=path.read_text()
                path.write_text(text.replace('K ','X '))
                self.assertRaises(ValueError,other.parse,i,True,directory)
                path.write_text(text.replace('落定 |','少一行 |'))
                self.assertRaises(ValueError,other.parse,i,True,directory)
                path.write_text(text.replace('is 1.','is 19.'))
                self.assertRaises(ValueError,other.parse,i,True,directory)

    def test_abstention_and_bad_input(self):
        c=w.wave(1,w.initial(1))[0]
        page=pages.page(w.derive(c,dict(seq=1,see=1,reject=1,end=None,**{'try':[]})))
        a=other.panel(c['id'],c['seed'],1,0,page,c['model'])
        self.assertIsNone(a['t'])
        self.assertEqual(a['value'],0)
        self.assertEqual(other.fold('u'),881)
        self.assertEqual(other.fold('i'+'a'*47),(10**47)%882)
        for word in ('','a'*49,'x',' ','u\n'):
            self.assertRaises(ValueError,other.fold,word)
