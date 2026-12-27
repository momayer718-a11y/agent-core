"""The extra matched subset must not affect the primary comparisons."""
import copy
import unittest
from . import matched as m, world as w, readout as ro, reproduce as rep
from .test_cost import fabricated,action
from .test_children import examples


class Matching(unittest.TestCase):
    def test_equal(self):
        def equal_choice(c):
            b=c['seed']
            goal=w.target(b,c['task'][1])
            v=c['view']
            free=next((l for l,o in v['options'].items() if o[1]==0),'')
            return [],action(c,goal,free)
        def arrange(c):
            b=c['seed']
            v=c['view']
            goal=w.target(b,c['task'][1]) if c['task'][0]!='Z' else None
            choices=ro.parse(b,2,v)[1]
            return [],action(c,goal if goal in choices.values() else choices['12'])
        h=fabricated(w.wave(1),equal_choice)
        children=fabricated(w.wave(2,w.handover(2,h)),arrange)
        pairs=m.compare(h,children)
        data=m.aggregate(pairs,True)
        self.assertEqual(data['all']['modes'],{'GL':36})
        self.assertEqual(data['all']['changes'],{'R':36,'R_more':36})
        for side,n in zip('CR',(0,36)):
            self.assertEqual(data['all'][side]['available'],n)
            self.assertEqual(data['all'][side]['found'],n)
        self.assertTrue(m.files(h,children))
        self.assertTrue(m.files(h))

    def test_filter(self):
        h,k=examples()
        pairs=m.compare(h,k)
        self.assertEqual(m.aggregate(pairs,True)['all']['n'],0)
        self.assertTrue(m.files(h,k))
        h=fabricated(w.wave(1),lambda c:([],None))
        self.assertTrue(all(t['missing'] and not t['included'] for t in m.compare(h)))

    def test_tampered_aggregates(self):
        h,_=examples()
        n=len(h)
        a=sum(len(x['tests']) for x in h.values())
        fake=dict(complete=True,double_read=True,activity=dict(visits=n,passes=0,trials=a,
                  numeric=n+a,actions=n*2+a,matched=n*2+a,commands=n*2+a,turns=n),
                  model_counts={k:28 for k in w.MODELS},scope_exceptions=[],visits_without_extra_tools=n,
                  host=dict(started=n,returned=n,peak=3,resumes=0,lists=90,order_mismatches=0))
        publication=dict(generation=1,visits=n,closed_gates=n,archived_databases=n,untaken=0,
                    extra_transfers=0,contact_lists=0,seconds_max=5,seconds_median=3,starts=1,
                    remote_checks=126,batch_sizes={'2':126},push_retries=0)
        self.assertEqual(rep.audit_numbers(1,h,fake,publication)['visits'],252)
        for k in ['matched','visits','trials','numeric','actions']:
            copy_=copy.deepcopy(fake)
            copy_['activity'][k]+=1
            with self.assertRaises(ValueError):
                rep.audit_numbers(1,h,copy_,publication)
        for key in ['remote_checks','closed_gates','archived_databases','contact_lists']:
            changed=publication|{key:publication[key]+1}
            with self.assertRaises(ValueError):
                rep.audit_numbers(1,h,fake,changed)
