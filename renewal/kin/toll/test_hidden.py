"""Cross-check admissible histories from printed pages using bit masks."""
from itertools import product
import json
import unittest

from . import hidden, independent as ir


def relation(x,y,z):
    return {(True,True,True):'constant',(True,False,False):'start',
            (False,True,False):'late',(False,False,True):'return',
            (False,False,False):'other'}[x==y,y==z,x==z]


def number(names,z):
    a=''.join(sorted(names[i] for i in range(10) if ir.bit(i)&z))
    return min(a,''.join(c for c in '0123456789' if c not in a))


class Hidden(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data=ir.load()
        cls.book=json.loads((ir.HERE/'orders.json').read_text())
        cls.report=json.loads((ir.HERE/'hidden.json').read_text())

    def test_all_options_and_paired_histories(self):
        rows=self.report['rows']
        self.assertEqual({r['id'] for r in rows},{k[:-1] for k in self.data[3]})
        self.assertEqual(len(rows),72)
        for r in rows:
            k=r['id']
            lay=self.book['layout'][str(int(k[:2]))]
            x,y=self.data[1][k],self.data[2][k]
            p,u=[self.data[3][k+tag]['z'] for tag in 'PU']
            def show(v):
                return number(lay['names'][3],v)
            self.assertEqual([show(v) for v in (x['z'],y['z'],p,u)],r['actual'])
            self.assertEqual(r['real'],[relation(x['z'],y['z'],v) for v in (p,u)])
            self.assertEqual((r['local'],r['score']),(x['local'],y['value']))
            panels=[]
            attempts=[]
            for g in (1,2):
                raw=(ir.HERE/ir.STAGES[g]/(k+'.md')).read_text()
                panels.append(raw.split('```text\n')[1].split('\n```')[0])
                acts,_=ir.expressions(raw)
                attempts.append([ir.canonical(lay['names'][g].index(c) for c in word.split()[0].upper())
                                 for word,_ in acts[:-1]])
            values,_=ir.prices(panels[0],self.book['panels'][k],lay['names'][1])
            a={z for z in ir.HALVES if values[z]-x['fee']==x['value'] and
               (ir.emit(z,lay['rotors'][1]) if x['local'] else ir.links(lay['base']))==y['mark']}
            m=self.data[3][k+'U']['mark']
            self.assertEqual(m,self.data[3][k+'P']['mark'])
            visible=set(ir.candidates(m))
            priced={z for z in visible if 20+(ir.MASK[z]&y['mark']).bit_count()==y['value']}
            rotated={z for z in ir.HALVES if ir.emit(z,lay['rotors'][2])==m}
            b=priced&rotated
            for label,values in [('visible',visible),('priced',priced),('rotated',rotated),('both',b)]:
                self.assertEqual(r['evidence'][label],sorted(map(show,values)))
            for mode in ('scores','match'):
                if mode=='match':
                    for vals,tried,actual in [(a,attempts[0],x['z']),(b,attempts[1],y['z'])]:
                        if actual in tried:
                            vals.intersection_update({actual})
                        else:
                            vals.difference_update(tried)
                row=r[mode]
                self.assertEqual(row['first'],sorted(map(show,a)))
                self.assertEqual(row['middle'],sorted(map(show,b)))
                joint={(relation(i,j,p),relation(i,j,u)) for i,j in product(a,b)}
                self.assertEqual(row['joint'],[list(q) for q in sorted(joint)])
                self.assertIn(r['real'],row['joint'])

    def test_joint_bounds_and_trial_condition(self):
        self.assertEqual(hidden.keep_trials([1,2,3],1,[3,3]),[1,2])
        self.assertEqual(hidden.keep_trials([1,2,3],3,[3,1,3]),[3])
        for mode in ('scores','match'):
            for name,agg in self.report['groups'].items():
                rows=[r for r in self.report['rows'] if name=='all' or name==r['id'][3]
                      or (name=='lost' and r['score']<24)]
                stats=agg[mode]
                self.assertEqual(len(rows),stats['n'])
                for kind in ('first','middle'):
                    self.assertEqual(sum(len(r[mode][kind])==1 for r in rows),stats[kind+'_unique'])
                for j,side in enumerate('PU'):
                    for term,observed in stats['by_price'][side].items():
                        # Directly add the lower and upper endpoints for each route.
                        def hit(label):
                            return int(label in ('late','constant') if term=='same' else label==term)
                        vals=[[hit(s[j]) for s in r[mode]['joint']] for r in rows]
                        self.assertEqual(observed,[sum(map(min,vals)),sum(hit(r['real'][j]) for r in rows),
                                                   sum(map(max,vals))])
        v=self.report['groups']['all']['scores']['by_price']
        self.assertEqual(v['P']['same'],[9,9,11])
        self.assertEqual(v['P']['late'],[8,9,11])
        self.assertEqual(v['U']['same'],[0,0,0])
