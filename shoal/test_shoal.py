from collections import Counter
from copy import deepcopy
import unittest

from .gate import parse
from .host import ARMS, design, make, tag, truth
from .order import rotated


class Rules(unittest.TestCase):
    def test_design(self):
        all_lanes = set()
        for t in range(6):
            for i in range(4):
                self.assertEqual(Counter(truth(i)),{'A':12,'B':12})
                for design_set in ([design(i,t,j) for j in range(4)],
                                   [design(j,t,i) for j in range(4)]):
                    arms,q,wants = zip(*design_set)
                    self.assertEqual(sorted(q),[7,9,10,11])
                    self.assertEqual(wants.count('A'),2)
                    self.assertEqual(set(arms),set(ARMS) if t else {'bare'})
                all_lanes.update(tag(i,t,k) for k in range(4))
        self.assertEqual(len(all_lanes),96)

    def test_grafts(self):
        last = [dict(body='AB'*12,route=list(range(k+1,k+7))) for k in range(4)]
        for t in range(1,6):
            for i in range(4):
                for k in range(4):
                    v,src = make(i,t,k,last)
                    self.assertEqual(v,rotated(rotated(v)))
                    arm = design(i,t,k)[0]
                    self.assertEqual(len(src),0 if arm=='bare' else 4)
                    for m,(a,b) in zip(v['items'],src):
                        self.assertEqual(a!=b,arm=='graft')
                        self.assertEqual(m['route'],last[b]['route'])
                        self.assertEqual(m['body'].count('?'),12 if arm=='half' else 0)

    def test_claims(self):
        v = dict(radar='A'*12+'?'*12,items=[dict(body='?'*12+'B'*12,route=list(range(1,7)))])
        args = ['RRRRRR','RRRRRR','MMMMMM','MMMMMM','m1','2','4','7','8','9']
        answer = parse(v,1,args)
        self.assertEqual(answer['copied'],[1])
        self.assertEqual(answer['body'],'A'*12+'B'*12)
        for idx,bad in [(0,'MMMMMM'),(2,'RRRRRR'),(2,'BBBBB'),(4,'m10'),(5,'1'),(4,'0')]:
            broken = list(args)
            broken[idx] = bad
            with self.assertRaises(ValueError):
                parse(v,1,broken)
        with self.assertRaises(ValueError):
            parse(v,0,args)
        with self.assertRaises(ValueError):
            parse(v,None,args)

    def test_full_shadow_design(self):
        from .active import readers
        from unittest.mock import patch
        from types import SimpleNamespace
        lives = {(i,5,k):SimpleNamespace(answer=dict(body='AB'*12,route=list(range(1,7))))
                 for i in range(4) for k in range(4)}
        new = {(i,k):list(range(7,13)) for i in range(4) for k in range(4)}
        with patch('shoal.active.bodies',return_value=new):
            seq = list(readers(None,lives))
        self.assertEqual(len({s[3] for s in seq}),32)
        for l,r in zip(seq[::2],seq[1::2]):
            self.assertEqual(l[:2],r[:2])
            self.assertNotEqual(l[2],r[2])
            self.assertEqual(l[4],r[4])
            for v in ['quality','want','radar']:
                self.assertEqual(l[5][v],r[5][v])
            for a,b in zip(l[5]['items'],r[5]['items']):
                self.assertEqual(a['body'],b['body'])
                self.assertNotEqual(a['route'],b['route'])

    def test_blind_swaps(self):
        from .swap import score, twins
        for i in range(4):
            for k in range(4):
                chart = dict(body='BA'*12, route=[2,3,4,5,6,7])
                pair = {t:(sites,v) for t,sites,v in twins(i,k,chart)}
                self.assertEqual(set(pair),{0,1})
                self.assertEqual(pair[0][0],pair[1][0])
                for t, (sites,v) in pair.items():
                    self.assertEqual(len(sites), 6)
                    self.assertEqual(Counter(v['items'][0]['body'][j] for j in sites), {'A':3,'B':3})
                    for j in range(24):
                        if j not in sites:
                            self.assertEqual(v['items'][0]['body'][j],chart['body'][j])
                def make(t, token):
                    sites,v = pair[t]
                    return sites,v,parse(v,1,[token*6]*4+list('123456'))
                metrics = score(i,make(1,'M'),make(0,'M'))
                self.assertEqual((metrics['net'],metrics['unmarked'],metrics['blind change']),(6,0,0))
                self.assertEqual(score(i,make(1,'A'),make(0,'A'))['net'],0)
                self.assertEqual(score(i,make(1,'A'),make(0,'B'))['net'],0)
                with self.assertRaises(ValueError):
                    score(i,make(0,'M'),make(1,'M'))

    def test_reappearing_menus(self):
        from .menu import menus, preview
        from unittest.mock import patch
        chartset = {i:{('main',5,k):dict(body='AB'*12,route=list(range(1,7)))
                       for k in range(4)} for i in range(4)}
        with patch('shoal.menu.pool',return_value=chartset):
            seq = list(menus(None,None))
        self.assertEqual(len({r[3] for r in seq}),32)
        for a,b in zip(seq[::2],seq[1::2],strict=True):
            self.assertEqual(a[:2],b[:2])
            self.assertNotEqual(a[2],b[2])
            self.assertEqual(a[4],b[4])
            self.assertEqual(a[6],b[6])
            self.assertEqual(len(set(a[6])),4)
            self.assertIn('可靠性未知',preview(a[5]))
            self.assertEqual(preview(a[5]),preview(b[5]))
            for x,y in zip(a[5]['items'],b[5]['items'],strict=True):
                self.assertEqual(x['route'],y['route'])
                self.assertEqual([j for j in range(24) if x['body'][j]!=y['body'][j]],a[4])
                self.assertEqual(Counter(x['body']),Counter(y['body']))

    def test_unchanged_relay(self):
        from .relay import cohort, compare
        from .swap import flip
        parents = {}
        for i in range(4):
            for p in range(4):
                for t in (0,1):
                    answer = truth(i) if t else ''.join(map(flip,truth(i)))
                    parents[i,p,t] = (list(range(6)),dict(
                        body=answer,codes=answer,route=list(range(1,7))))
        data = {}
        seq = list(cohort(parents))
        self.assertEqual(len(set(v[3] for v in seq)),32)
        for i,k,t,lane,sites,v in seq:
            p = (k-1)%4
            source = parents[i,p,t][1]
            self.assertEqual(v['items'],[dict(body=source['body'],route=source['route'])])
            self.assertEqual(v['radar'].count('?'),12)
            self.assertEqual(sum(a==b for a,b in zip(v['radar'],truth(i))),11)
            self.assertEqual(sum(v['radar'][j]=='?' for j in sites),3)
            data[i,p,t] = v,source
        results = compare(parents,data)
        for key in ('blind','seen'):
            self.assertEqual(results[key]['n'],48)
            self.assertEqual(results[key]['net'],48)
            self.assertEqual(results[key]['unmarked throughout'],48)
        for (i,p,t),(v,old) in data.items():
            data[i,p,t] = v,dict(body=truth(i),codes=truth(i))
        self.assertEqual(compare(parents,data)['all']['net'],0)
