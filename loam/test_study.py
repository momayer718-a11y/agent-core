import io
from contextlib import redirect_stdout
from collections import Counter
from pathlib import Path
import sqlite3
import tempfile
import unittest
from . import world as w, station, check, surface as t

CASES = list(w.schedule())


class Ecology(unittest.TestCase):
    def test_allocation(self):
        self.assertEqual(len(CASES), 544)
        self.assertEqual(len({c['id'] for c in CASES}), 544)
        self.assertEqual(Counter(c['model'] for c in CASES), dict.fromkeys(w.MODELS,136))
        by = {c['id']:c for c in CASES}
        for c in CASES:
            if c['gen']:
                parent = by[c['parent']]
                self.assertLess(parent['pos'], c['pos'])
                self.assertEqual(parent['seed'], c['seed'])
                self.assertNotEqual(parent['model'], c['model'])
                self.assertNotEqual(parent['cost'], c['cost'])
        for m in w.MODELS:
            self.assertEqual(Counter((c['cost'],len(w.original(c['seed']))) for c in CASES
                                      if c['model']==m and not c['gen']),
                             {(0,100):2,(1,100):2,(0,18):2,(1,18):2})

    def test_universality(self):
        for c in CASES:
            for picks in ([],[2],[3,4,7],list(range(18)),list(range(50)),list(range(1,100,2))):
                v=w.view(c,picks)
                self.assertEqual(v,check.rebuild(c,picks))
                self.assertEqual(set(v),{'fruit','cost'})
                if c['arm']=='D':
                    self.assertFalse(set(v['fruit']) & set(picks))
                if c['arm']=='P' and len(picks)>=18:
                    self.assertTrue(set(v['fruit']) <= set(picks))
                if c['arm'] in 'PDS':
                    self.assertEqual(len(set(v['fruit'])),18)
                    self.assertEqual(w.view(c,[]),w.view(dict(c,arm='S'),[5]))
                if c['arm'] in 'SR':
                    self.assertEqual(w.view(c,[]),v)

    def test_deletion(self):
        # Competing programs with the same effect, including a finite-only alias.
        values=[t.select(k) for k in ('x<5','4>=x','x%10<5')]
        for c in CASES:
            self.assertEqual(len({t.dump(w.view(c,x)) for x in values}),1)
        self.assertTrue(check.compare('x<5','4>=x')['extended'])
        self.assertFalse(check.compare('x<5','x%10<5')['extended'])
        self.assertFalse(check.compare('x<0','0')['same'])

    def test_feedback_changes_the_next_field_only(self):
        for a in 'PDSR':
            vs=[w.field(3,1,a,t.select(k)) for k in ('x<5','x>=5')]
            self.assertEqual(vs[0]==vs[1],a in 'SR')
        self.assertEqual(w.field(3,1,'D',t.select('x<5')),w.field(3,1,'P',t.select('x>=5')))

    def test_table_and_nothing_else(self):
        for c in CASES:
            intro = t.show(w.view(c,[1,2]))
            for k in ('gpt-', 'seed', '试验', '后代', '记忆', '上次', 'github', '历史'):
                self.assertNotIn(k,intro)

    def test_numeric_cases(self):
        for expr in ('x<5', 'y==x', 'abs(x-y)<=1','not (x==y)', 'x+2*y%3==1 or x//2==2',
                     '1<=x<y<7','(x+y)%2','(x-6)//3','1 and 3','-x%2','abs(-x)>=0'):
            self.assertEqual(t.select(expr),list(check.exact(expr)))
        for expr in ('__import__("os")', 'x.real', 'a', 'abs', 'x<<2', 'x**10', 'y%0',
                     'x//y', '1.0', '0x3', '1 # abc', 'x'+' '*60, '999*999*999*999*999'):
            self.assertEqual(t.step(w.view(CASES[0]),['end',expr])[0], 'reject',expr)

    def test_synthetic_five_generations(self):
        # Dry run only, never added to the study. Exercise the full handover and revocation.
        with tempfile.TemporaryDirectory() as tmp, redirect_stdout(io.StringIO()):
            base=Path(tmp)
            r,g,l=[base/f for f in ('private','gate','lab')]
            r.mkdir()
            g.mkdir()
            plan=station.prepare(r,g,l)
            self.assertEqual(station.verify(r),plan)
            plan={'rows':plan['rows'][:136], 'gate':str(g),'lab':str(l)}
            for cycle in range(5):
                q=station.run(r,plan,0)
                self.assertEqual(len(q['pending']),32 if cycle else 8)
                for ident,_,n in q['pending']:
                    f=g/ident
                    self.assertEqual(n,0)
                    self.assertIn('采集盘',t.submit(f,['see']))
                    self.assertIn('未封存',t.submit(f,['end','x>=0']))
                    self.assertIn('格数',t.submit(f,['try','x+y<9']))
                    self.assertIn('已封存',t.submit(f,['end','x<5' if cycle%2==0 else 'x>=5']))
                    self.assertEqual(t.submit(f,['end']),'已封存')
            self.assertEqual(station.run(r,plan,0)['sealed'],136)
            self.assertFalse(list(g.glob('*.sqlite')))
            self.assertEqual(len(list((r/'archive').glob('*.sqlite'))),136)
            for f in g.iterdir():
                self.assertEqual(f.read_bytes(),station.CLOSED)
            for c in plan['rows']:
                v=station.read(r/'ground'/c['id'])
                a=station.read(r/'sealed'/c['id'])
                self.assertEqual(a['row']['view'],v)
                self.assertEqual(a['row']['counts']['reject'],1)
            case=plan['rows'][0]
            a=station.database(r/'archive',case['name'])
            db=sqlite3.connect(a)
            db.execute("update ops set msg='altered' where seq=1")
            db.commit()
            db.close()
            with self.assertRaises(ValueError):
                check.inspect(a,case['name'])


if __name__=='__main__':
    unittest.main()
