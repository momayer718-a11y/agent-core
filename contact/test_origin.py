from fractions import Fraction
from collections import Counter
from unittest import TestCase
from . import desktop, localnull, orientation, port, reflex, repair, stability, trace, world
from .loops import bits
from .test_contact import histories


class Alternatives(TestCase):
    def test_conditional_reference(self):
        out=localnull.summarize([Counter({-3:2,4:1}),Counter({2:1,5:2})],6)
        self.assertEqual(out['total'],9)
        self.assertEqual(out['right_count'],3)
        self.assertEqual(out['left_count'],7)
        self.assertAlmostEqual(out['expectation'],10/3)

    def test_exact_mirror(self):
        h=histories()
        d={}
        for i in world.ISLES:
            for j in world.PLATES:
                for role in 'AD':
                    v,t=world.setup(h,{},(role,i,j))
                    positions=port.output('B',v['lamps'])
                    tool={'code':'B'} if v['fee'] else {'pins':positions}
                    d[role,i,j]=dict(tool=tool,picked=positions,method='wire' if v['fee'] else 'take')
        result=stability.assess(h,d)['matched']
        self.assertEqual(result['pairs'],64)
        self.assertEqual(result['moving_names_fixed_lamps 4'],result['fixed_names_moving_lamps 0'])

    def test_receipt_guard(self):
        def command(sub):
            return f"""/bin/zsh -lc "python3 -B 'GATE' {sub}" """
        panel=dict(ink={},limit=3,lamps=['0000']*16,slot=None,fee=3)
        log=[['see'],['pass']]
        calls=[command(x) for x in ['see','tap 1 2 3 4','pass','see']]
        summary=desktop.align(panel,[],log,calls,['true@3'])
        self.assertEqual(summary['valid'],2)
        self.assertEqual(summary['invalid'].total(),2)
        self.assertEqual(summary['extra']['after true'],1)
        with self.assertRaises(ValueError):
            desktop.align(panel,[],log,calls[1:],[])
        with self.assertRaises(ValueError):
            desktop.parse('/bin/zsh -lc "python3 -B different see"')

    def test_reflection(self):
        a=set(range(1,9))
        b=set(range(9,17))
        neutral=set(range(5,13))
        for target in (a,b,neutral):
            strategies=reflex.alternatives(a,target,{1:1 in target},a,2)
            for name,n in [('one',1),('three',3)]:
                dist,fee=strategies[name]
                self.assertEqual(reflex.expected(dist,target,fee),(0 if target==neutral else 24)-n)
        wrong=reflex.alternatives(a,b,{1:False},a,0)
        self.assertEqual(reflex.expected(wrong['borrowed'][0],b,1),23)
        self.assertFalse(reflex.vote(a,{1:False}))
        self.assertTrue(reflex.vote(a,{}))
        self.assertEqual(reflex.prob(a,neutral,3),Fraction(1,2))
        idle=reflex.alternatives(set(),a,{},a,1)
        self.assertEqual(reflex.expected(idle['one'][0],a,0),0)

    def test_truth_and_its_opposite(self):
        mask=bits(range(8))
        for i in range(9):
            candidate=bits(range(i,i+8))
            forward=orientation.observe(candidate,mask)
            reverse=orientation.observe(candidate^trace.FULL,mask)
            self.assertEqual(forward['sensed'],reverse['sensed'])
            self.assertEqual(forward['direct'],-reverse['direct'])
        self.assertEqual(orientation.observe(mask,mask)['sensed'],23)
        self.assertEqual(orientation.observe(bits(range(4,12)),mask)['sensed'],-1)

    def test_exact_fidelity(self):
        old=bits(range(8))
        for fixed,n in [(True,70),(False,4900)]:
            pool=list(trace.candidates(old,bits(range(4)),fixed))
            self.assertEqual(len(pool),n)
            self.assertEqual(len(set(pool)),n)
            for word in pool:
                self.assertEqual(word.bit_count(),8)
                self.assertEqual((old&word).bit_count(),4)
                if fixed:
                    self.assertEqual(old&word,bits(range(4)))

    def test_individual_edges(self):
        # The two output unions coincide but no single edge carries a common point.
        first=3
        val=trace.downstream(first,[1,2,0,0],[1,2,0,0],[2,1,0,0])
        self.assertEqual(val[0],3)
        self.assertEqual(val[-1],0)
        obs=trace.observe(3,0,3,val,[0]*4)
        self.assertEqual((obs['b_error'],obs['c_error'],obs['path_error']),(2,2,0))
        val=trace.downstream(first,[1,2,0,0],[1,2,0,0],[1,2,0,0])
        self.assertEqual(val[-1],3)

    def test_only_fix_an_error(self):
        goal=bits(range(8))
        self.assertEqual(list(repair.repair_one(goal,goal)),[goal])
        for n in range(1,9):
            starter=bits(range(n,n+8))
            options=list(repair.repair_one(starter,goal))
            self.assertEqual(len(options),n*n)
            self.assertEqual(len(set(options)),len(options))
            self.assertTrue(all((word&goal).bit_count()==9-n and (word^starter).bit_count()==2 and
                                word.bit_count()==8 for word in options))
