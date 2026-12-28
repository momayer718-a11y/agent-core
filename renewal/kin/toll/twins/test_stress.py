import unittest
from itertools import combinations
from . import stress as s
from .test_work import example


def direct(layers):
    # Join connected components without enumerating the 126 cuts.
    blocks=[{c} for c in '0123456789']
    for e in layers:
        touching=[b for b in blocks if b.intersection(e)]
        blocks=[b for b in blocks if b not in touching]+[set().union(*touching)]
    result=[]
    for width in range(1,len(blocks)+1):
        for picked in combinations(blocks,width):
            bag=set().union(*picked)
            if '0' in bag and len(bag)==5:
                result.append(''.join(sorted(bag)))
    return sorted(result)


class SecondFailure(unittest.TestCase):
    def test_fault_catalogue(self):
        d=s.structure()
        self.assertEqual(d['changes'],[[1,3,3,7],[1,6,7,5],[3,5,7,6]])
        n=0
        for item in d['rows']:
            g=item['base']
            rails=list(g['red']+g['blue'])
            for case in item['cases']:
                edge=case['added']
                now=rails+([edge] if edge else [])
                self.assertEqual(direct(now),case['full'])
                for pos,e in enumerate(rails):
                    name=('red-' if pos<4 else 'blue-')+e
                    left=now[:pos]+now[pos+1:]
                    self.assertEqual(direct(left),sorted(case['full']+case['new'][name]))
                    n+=1
        self.assertEqual(n,882)

    def test_different_fates(self):
        a=s.graph(4)
        b=s.graph(9)
        self.assertEqual((a['close'],a['gain'],b['close'],b['gain']),('15',2,'07',0))
        r=next(x for x in s.graph(13)['cases'] if x['added']=='59')
        self.assertEqual(r['full'],['01234'])
        self.assertEqual(r['new']['red-69'],['02468'])
        self.assertEqual(r['stable'],6)

    def test_absent_and_tied(self):
        q=s.check(example())
        self.assertEqual(q['groups']['Fafter']['direction'],'no links')
        self.assertFalse(q['pairs'])
        self.assertIn('无法检验',s.report(q))
        a={'added':'01','closed':False,'gain':0,'seed':1,'id':'a'}
        b=dict(a,closed=True,id='b')
        self.assertEqual(s.summary([a,b])['direction'],'failed')
        self.assertEqual(s.summary([b])['direction'],'majority')
