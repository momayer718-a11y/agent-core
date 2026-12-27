"""Independent permutation count by ordering four disjoint pairs and two free ends."""
from itertools import permutations, product
from collections import Counter
import unittest

from . import symmetry as s, world as w, origins as o, readout as rd


def preserved(state):
    rail=max(state,key=lambda k:len(state[k]))
    full=state[rail]
    free=''.join(c for c in o.ALPH if c not in ''.join(full))
    source=''.join(full)+free
    for pairs in permutations(full):
        for directions in product((1,-1),repeat=len(full)):
            prefix=''.join(e[::i] for e,i in zip(pairs,directions,strict=True))
            for rest in permutations(free):
                name=dict(zip(source,prefix+''.join(rest),strict=True))
                def edge(e):
                    return ''.join(sorted(map(name.get,e)))
                if all(sorted(edge(e) for e in edges)==edges for edges in state.values()):
                    yield ''.join(name[c] for c in o.ALPH)


class Orbit(unittest.TestCase):
    def test_all_permutations(self):
        for v in s.gather()['rows']:
            a=v['graph']
            found=list(preserved(a))
            self.assertEqual(len(found),v['automorphisms'])
            self.assertEqual(set(found),set(s.bijections(a,a)))
            images=Counter()
            for p in found:
                e=''.join(sorted(p[int(c)] for c in v['removed']))
                g={p[int(c)] for c in v['old']}
                if '0' not in g:
                    g=set(p)-g
                images[e,''.join(sorted(g))]+=1
            self.assertEqual(images,{(r['edge'],r['zone']):r['ways'] for r in v['images']})

    def test_two_alphabets(self):
        for b in o.MAIN:
            for g in w.STAGES:
                for z in o.CUTS:
                    text=rd.render(b,g,z)
                    self.assertEqual(text[0],'0' if g==1 else 'A')
                    self.assertEqual(w.decode(b,g,text),z)
                    alphabet=o.ALPH if g==1 else 'ABCDEFGHJK'
                    self.assertEqual(w.decode(b,g,''.join(q for q in alphabet if q not in text)),z)

    def test_concrete_four(self):
        row=s.inspect(13,'F')
        self.assertEqual(row['edges'],['45','47','59','79'])
        self.assertEqual(row['zones'],['01234','02457'])
        self.assertTrue(all(item['ways']==2 for item in row['images']))
