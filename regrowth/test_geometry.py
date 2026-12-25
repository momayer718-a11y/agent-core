"""Selection, matching, counterfactual substitution and null controls on invented actions."""
import ast,unittest
from itertools import product
from . import criteria as c,environments as e,geometry as g,consequence,pairs,repetition as rep,surface,family,recovered


def event(i,a,model,expression=None,sense=True,manual=None):
    view,key=e.geometry(i,a)
    commands=[['see']]
    if sense:
        commands.append(['sense','2'])
    if expression:
        expr=ast.unparse(c.Change(key['roles']).visit(c.parse(expression)))
        commands.append(['calc',expr])
    commands.append(['end'] if manual is None else ['end']+list(map(str,manual)))
    ops=[]
    for cmd in commands:
        t,msg,answer=surface.step(view,cmd)
        ops.append((cmd,msg,t))
    return dict(name=str(i)+a+model,seed=i,model=model,arm=a,key=key,phase=0,ops=ops,answer=answer)


class Reading(unittest.TestCase):
    def test_shorter_recovery(self):
        cases=[event(4,'B',m,v) for m,v in zip(e.MODELS,[recovered.SHORT,
               'where(g,0,'+recovered.SHORT+')','last('+pairs.BELT+')','any('+pairs.FLAT+')'],strict=True)]
        result=recovered.report(cases)
        self.assertEqual(result['probe_rows'],146)
        self.assertEqual(result['exact_predicate_truth_vectors'],510)
        self.assertEqual(len(result['equivalent_on_bank']),1)
        self.assertEqual(len(result['includes_any']),2)
        self.assertEqual(sum(d['entire'] for d in result['includes_any']),1)
        self.assertTrue(result['equivalent_on_bank'][0]['exact_any'])
        self.assertEqual(result['counts']['old_exact'],0)

    def test_distinct_predicates(self):
        tests=[('abs(x-u)+a<=p/2',{'x inside<='}),
               ('abs(x-u)<p/2',{'x center<'}),
               ('abs(x-u)<p/2+a',{'x touch<'}),
               ('2*abs(u-x)<=p+2*a and abs(z-w)<=c+q/2',{'x touch<=','z touch<=','xz touch<='}),
               ('abs(x-u)<=q/2+a',set()),('abs(x-u)<=p/2+3',set()),('abs(x)<=p/2+a',set())]
        for expr,out in tests:
            self.assertEqual(family.probe(c.parse(expr)),out)
            row=event(2,'B',e.MODELS[1],expr)
            self.assertEqual(family.labels(row),out)
        z=family.report([event(0,'B',e.MODELS[j],expr) for j,expr in enumerate([
            'abs(x-u)+a<=p/2','abs(x-u)<=p/2+a','abs(x-u)<=p/2+a'])])
        self.assertEqual(z['repetition']['matched']['x_any'],3)
        self.assertEqual(z['repetition']['matched']['x_same'],1)

    def test_factorial(self):
        fake=[dict(name=str(i)+a+m,seed=i,arm=a,model=m,role=int(a in 'AB'),letter=0,strict=0)
              for i,a,m in product(range(20),'ABCD',e.MODELS)]
        z=g.contrast(fake)
        self.assertEqual(z['semantic']['plus'],20)
        self.assertEqual(z['semantic']['difference'],160)
        self.assertEqual(z['names']['tie'],20)
        self.assertEqual(g.contrast(fake[1:])['semantic']['n'],19)
        self.assertEqual(g.contrast(fake[1:],False)['semantic']['difference'],159)
        self.assertEqual(g.pairing(fake)['cells']['B']['joint_role'],20)
        self.assertEqual(g.pairing(fake)['cells']['D']['joint_role'],0)

    def test_early_calculation(self):
        first=event(4,'B',e.MODELS[0],'sum('+c.RULE+')',False)
        second=event(5,'C',e.MODELS[1],'sum(0*('+c.RULE+'))')
        a=consequence.report([first,second])
        self.assertEqual(a['visit']['all']['before_sample'],1)
        self.assertEqual(a['visit']['all']['truth_different'],1)
        self.assertEqual(a['visit']['all']['zero_different'],0)
        self.assertEqual(a['commands']['all']['zero_rows'],0)
        self.assertEqual(a['cases'][1]['truth_rows'],0)
        self.assertEqual(a['cases'][1]['axis_rows'],0)
        self.assertEqual(g.outcome(first)['letter'],0)
        self.assertEqual(g.outcome(second)['role'],1)

    def test_complete_and_partial(self):
        four=event(4,'B',e.MODELS[0],pairs.ORIGINAL)
        part=event(1,'A',e.MODELS[1],'sum('+pairs.BELT+')')
        z=pairs.shifted([four,part])
        self.assertEqual(z['score']['all']['xy'],2)
        self.assertEqual(z['score']['all']['whole'],1)
        self.assertEqual(z['score']['all']['frame'],1)
        self.assertEqual(z['score']['all']['other_total'],19)
        self.assertEqual(z['score']['all']['other_matches'],0)

    def test_recurrence(self):
        a=event(7,'B',e.MODELS[0],'sum(2*x)',manual=[1,0,2,3,4,1])
        b=event(7,'B',e.MODELS[1],'sum(x+x)',manual=[1,0,2,3,4,1])
        c0=event(8,'B',e.MODELS[0],'sum(x+x)')
        d=event(8,'B',e.MODELS[1],'sum(x+x)')
        r=rep.report([a,b,c0,d])
        self.assertEqual(r['pairs']['all matched']['result'],1)
        self.assertEqual(r['pairs']['all matched']['function'],2)
        self.assertEqual(r['pairs']['all matched']['role'],1)
        self.assertEqual(r['pairs']['all offset']['pairs'],2)
        self.assertEqual(r['recurrence']['counts']['role']['across_both'],1)
        self.assertFalse(rep.functional('x+0'))
        self.assertFalse(rep.functional('sum(x-x)'))
        self.assertNotEqual(rep.functional('sum(x)'),rep.functional('sum(y)'))
        self.assertEqual(rep.flatten_mapping('sum(a+b+a)'),rep.flatten_mapping('sum(q+x+q)'))
        self.assertNotEqual(rep.flatten_mapping('sum(a+b+a)'),rep.flatten_mapping('sum(q+x+x)'))
        empty=[event(4,'C',m,sense=False) for m in e.MODELS]
        result=rep.report(empty)
        self.assertEqual(result['pairs']['all matched']['bare'],6)
        self.assertEqual(sum(result['pairs']['all matched'][k] for k in rep.LEVELS if k!='bare'),0)
