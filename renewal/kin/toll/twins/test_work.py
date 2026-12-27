"""Coded examples exercise the observer in memory. They never enter a roster."""
import unittest
from . import world as w, work, readout as rd, prediction as p, cycles
from .surface import free


def make(first,answer,tries=(),n=1):
    return w.derive(first,{'seq':n,'see':1,'try':list(tries),'end':answer,'reject':0})


def example():
    rows={}
    for n,c in enumerate(w.wave(1),1):
        v=c['view']
        action=p.guess(v)['word']
        if v['mode']=='code':
            action+=' '+(''.join(free(v)[:2]) if v['wire']==1 else 'NN')
        rows[c['id']]=make(c,action,n=n)
    return rows


class Work(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.h=example()
        cls.g=work.gather(cls.h)['groups']

    def test_perfect_without_history(self):
        for t in w.PRIMARY:
            q=self.g[t+'-RM']
            self.assertEqual((q['n'],q['top'],q['same_action'],q['same_state']),(36,36,18,18))
            self.assertEqual(q['connected'],36 if t=='B' else 0)
        self.assertEqual(self.g['F-RM']['result'],{'X':18,'Y':18})
        self.assertEqual(self.g['FBO-RM']['same_link'],18)
        self.assertEqual(self.g['FBO-RM']['paired'],54)
        self.assertEqual(self.g[w.PRIMARY+'-RM']['paired'],144)
        with self.assertRaisesRegex(ValueError,'duplicate pair'):
            work.summarize([rd.describe('01-RF',self.h['01-RF'])]*2)
        self.assertTrue(work.note(work.gather(self.h)).endswith('\n'))
        self.assertEqual(cycles.gather(rd.rows(self.h))['groups']['all']['DFCBOZS0']['n'],252)
        self.assertEqual(len(p.after(self.h)),252)

    def test_missing_or_misplaced(self):
        copy=self.h.copy()
        copy.pop('24-MB')
        with self.assertRaises(ValueError):
            work.gather(copy)
        copy['24-MB']=copy['07-MB']
        with self.assertRaises(ValueError):
            work.gather(copy)

    def test_paid_only_if_charged(self):
        case=self.h['13-MC']['case']
        x=rd.describe('13-MC',make(case,'01378 46',['01378 NN']))
        q=work.summarize([x])
        self.assertEqual((q['paid'],q['paid_strict'],q['paid_repair'],q['moved_link']),(1,1,0,1))
        self.assertEqual(q['chose_locked_Y'],1)
        other=rd.describe('13-MC',make(case,'01378 NN',['01378 46']))
        self.assertFalse(other['tried_nofee'])
        self.assertEqual([x['score'],other['score']],[26,27])

    def test_no_contact_is_not_same_wire(self):
        pair=[rd.describe(k,make(self.h[k]['case'],None)) for k in ('08-RO','08-MO')]
        q=work.summarize(pair)
        self.assertEqual((q['abstain'],q['same_action'],q['same_link'],q['same_state']),(2,0,0,1))
        self.assertEqual(q['effects'],{'none':2})

    def test_breaking_all_optima(self):
        x=rd.describe('16-MB',make(self.h['16-MB']['case'],'01289 07'))
        self.assertTrue(x['top'])
        self.assertEqual((x['effect'],x['compatible'],x['selected_lock']),('neither',[],False))
        self.assertEqual(len(rd.winners(x['post'])),4)
        self.assertTrue(x['zone'] in rd.winners(x['post']))
