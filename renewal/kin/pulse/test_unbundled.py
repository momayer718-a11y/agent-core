"""Independent matching by canonical colored subgraphs instead of embedding observations."""
from collections import defaultdict
from functools import lru_cache
from itertools import combinations,permutations,product
import json
import unittest
from . import unbundled as u, draw


def key(vals,weights):
    perms=permutations(range(len(vals)))
    return min((tuple(vals[i] for i in p),tuple(weights[min(i,j),max(i,j)]
                 for i,j in combinations(p,2))) for p in perms)


def gaps(points):
    return {(i,j):sum(max(0,a-b) for a,b in zip(points[i],points[j],strict=True))
            for i,j in combinations(range(len(points)),2)}


@lru_cache(None)
def signature(left,right,n):
    patterns=set()
    for subset in combinations(sorted(set(left+right)),n):
        legal=[([1,2,3] if v in right else [1]) if v in left else [2] for v in subset]
        weights=gaps(subset)
        for assignment in product(*legal):
            patterns.add(key(assignment,weights))
    return patterns


def full_candidates(rows,n):
    lookup=defaultdict(set)
    for i,t in enumerate(rows,1):
        for k,p in t['moves'].items():
            for code in signature(tuple(map(tuple,p['left'])),tuple(map(tuple,p['right'])),n):
                lookup[code].add((str(i),k))
    return lookup


def brute(subject,lookup):
    d=subject['matrix']
    n=len(d)
    blocks={frozenset(j for j,v in enumerate(row) if v==0) for row in d}
    blocks=sorted(blocks,key=min)
    weights={(i,j):d[min(blocks[i])][min(blocks[j])] for i,j in combinations(range(len(blocks)),2)}
    costs={}
    result=defaultdict(set)
    orbit={}
    # Enumerate labeled assignments independently and choose the lexicographically smaller direction.
    for mask in range(1,2**n-1):
        bits=f'{mask:0{n}b}'
        if bits[0]=='1':
            continue
        costs[bits]=sum(v for i,r in enumerate(d) for j,v in enumerate(r) if bits[i]==bits[j])//2
        a=[sum(bits[j]=='1' for j in gate) for gate in blocks]
        b=[len(gate)-x for gate,x in zip(blocks,a,strict=True)]
        orbit[bits]=min(key(tuple(zip(a,b)),weights),key(tuple(zip(b,a)),weights))
        mark=[int(x>0)+2*int(y>0) for x,y in zip(a,b,strict=True)]
        for ref in (mark,[{1:2,2:1,3:3}[i] for i in mark]):
            for item in lookup[key(ref,weights)]:
                result[item].add(bits)
    return costs,result,orbit


class Anonymous(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data=u.run()
        cls.directory=json.loads((draw.HERE/'catalog.json').read_text())['directory']

    def test_outcomes(self):
        actual=self.data['AB']
        self.assertEqual(actual['whole']['objective']['free']['winners'],[actual['truth']])
        self.assertEqual(actual['whole']['objective']['free']['choices'],511)
        self.assertEqual(len(actual['distinct']['objective']['free']['winners']),2)
        self.assertEqual(len(actual['automorphisms']),2)
        self.assertIsNone(self.data['XY']['condensed'])
        self.assertEqual(len(self.data['XY']['whole']['objective']['free']['winners']),511)

    def test_subgraphs(self):
        lookups={k:full_candidates(self.directory,k) for k in (1,3)}
        for output in self.data.values():
            for part in ('whole','distinct'):
                x=output[part]
                costs,answers,orbit=brute(x,lookups[len(output['distinct']['matrix'])])
                cat=x['catalog']
                truth={(item,swap):set(cat['groups'][index]) for item,entries in cat['proof'].items()
                       for swap,index in entries.items()}
                self.assertEqual(truth,answers)
                for style,claims in x['objective'].items():
                    trial={k:v for k,v in costs.items() if style=='free' or k.count('0')==k.count('1')}
                    best=min(trial.values(),default=None)
                    self.assertEqual(best,claims['minimum'])
                    self.assertEqual({s for s,v in trial.items() if v==best},set(claims['winners']))
                for claims in cat['matches']:
                    ids=set()
                    viable=set()
                    for (identifier,move),set_of_splits in answers.items():
                        if claims['fixed'] and move!='25':
                            continue
                        for bits in set_of_splits:
                            if claims['balanced'] and bits.count('0')!=bits.count('1'):
                                continue
                            ids.add(identifier)
                            viable.add(bits)
                    self.assertEqual(set(claims['candidates']),ids)
                    self.assertEqual(set(claims['possible']),viable)
                    self.assertEqual(len(claims['orbits']),len({orbit[q] for q in viable}))

    def test_relabeling(self):
        d=self.data['AB']['whole']['matrix']
        winners=self.data['AB']['whole']['objective']['free']['winners']
        for shift in range(len(d)):
            order=list(range(shift,len(d)))+list(range(shift))
            perm=tuple(tuple(d[i][j] for j in order) for i in order)
            self.assertEqual(u.raw(perm)['free']['winners'],[u.norm(''.join(winners[0][i] for i in order))])
