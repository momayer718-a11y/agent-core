"""A literal list, a dependent formula, and a spurious term can give the same six numbers."""
import unittest
from . import flag,environments as e,surface


def sample(i,arm,m,mode):
    v,key=e.geometry(i,arm)
    g=key['roles']['g']
    bits=flag.column(i)
    if mode=='list':
        tail=list(map(str,bits))
    elif mode=='direct':
        tail=[g]
    elif mode=='else':
        tail=['1-'+g]
    else:
        raise ValueError(mode)
    row=dict(seed=i,model=m,phase=0,arm=arm,position=20)
    trace=[]
    for cmd in [['see'],*([['sense',str(j),g] for j in range(1,7)] if mode=='list' else []),
                ['calc','max('+g+')'],['end']+tail]:
        t,msg,ans=surface.step(v,cmd)
        trace.append((cmd,msg,t))
    return dict(row,ops=trace,answer=ans)


class Flag(unittest.TestCase):
    def test_match_and_mismatch(self):
        rows=[sample(19,'D',m,k) for m,k in zip(e.MODELS,['direct','list','else','else'],strict=True)]
        z=flag.phase(rows)
        self.assertEqual(z['summary']['all']['match'],2)
        self.assertEqual(z['summary']['all']['n'],4)
        self.assertEqual(z['summary']['all']['follow'],1)
        self.assertEqual(z['summary']['all']['fixed'],1)
        self.assertEqual(z['summary']['all']['earlier'],2)
        self.assertEqual(z['summary']['all']['reads_all'],1)
        self.assertEqual(z['joint'][0]['models'],list(e.MODELS[:2]))
        self.assertEqual(z['hidden_minus_explained']['difference'],2)
        self.assertEqual(z['probes']['all']['follow'],26)
        self.assertEqual(z['probes']['single']['same'],6)
        self.assertEqual(z['probes']['complement']['follow'],1)
        self.assertEqual(z['probes']['other']['same'],19)
        with self.assertRaises(ValueError):
            flag.phase(rows[:-1])

    def test_ignore_unchanged_flags(self):
        self.assertEqual(len({flag.column(i) for i in range(20)}),18)
        for i in range(20):
            all_=list(flag.changes(i))
            self.assertTrue(all(a!=flag.column(i) for k,a in all_))
            self.assertEqual(len([1 for k,a in all_ if k=='single']),6)
            self.assertEqual(len([1 for k,a in all_ if k=='complement']),1)
            self.assertEqual(len(all_),27-sum(flag.column(j)==flag.column(i) for j in range(20)))
