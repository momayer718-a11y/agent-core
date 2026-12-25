"""Small counterexamples and isolation checks. No participant or archive access."""
import ast,collections,sqlite3,subprocess,sys,unittest
from itertools import combinations
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from . import environments as e,prepare,roster,surface,criteria as c


class Worlds(unittest.TestCase):
    def test_pairs(self):
        for i in range(e.BLOCKS):
            decoded={}
            for a in 'ZLRT+-':
                view,key=e.signal(i,a)
                lines=view['screen'].splitlines()
                if a=='T':
                    streams={x:'' for x in lines[0].split()}
                    for row in lines[:17][1:]+lines[18:]:
                        for col,value in zip(streams,row.split(),strict=True):
                            streams[col]+='○●'.index(value).__str__()
                else:
                    streams={x:a0+a1 for x,a0,a1 in map(str.split,lines)}
                raw={k:streams[z] for k,z in key['alias'].items()}
                self.assertEqual(e.digest(raw),key['numbers'])
                decoded[a]=raw
                for start in (0,16):
                    bits={k:v[start:start+16] for k,v in raw.items()}
                    self.assertEqual({s.count('0') for s in bits.values()},{8})
                    found=[''.join(p) for p in combinations(e.SIG,2) if all(x!=y for x,y in
                             zip(bits[p[0]],bits[p[1]],strict=True))]
                    self.assertEqual(found,[key['pair']] if key['pair'] else [])
                    self.assertEqual(len(set(bits.values())),6)
                self.assertEqual(bool(view['request']),a in '+-')
            self.assertEqual(decoded['T'],decoded['L'])
            self.assertEqual(decoded['-'],decoded['Z'])
            self.assertEqual(decoded['+'],decoded['L'])
            changed=lambda a,b: sum(decoded[a][k]!=decoded[b][k] for k in e.SIG)
            self.assertEqual([changed(*p) for p in ('ZL','ZR','LR')],[1,1,2])

    def test_sensor_controls(self):
        for i in range(e.BLOCKS):
            original,k0=e.geometry(i,'A')
            for arm in 'ABCD':
                v,k=e.geometry(i,arm)
                self.assertEqual(v['order']==original['order'],arm in 'AC')
                self.assertEqual('物件' in v['schema'],arm in 'AB')
                self.assertEqual([v['columns'][a] for a in v['order']],
                                 [original['columns'][b] for b in original['order']])
                expr=ast.unparse(c.Change(k['roles']).visit(c.parse(c.RULE)))
                self.assertEqual(c.test_formula(expr,k['roles'])['role'],1)
                self.assertEqual(c.test_formula(expr,k['roles'])['letter'],int(arm in 'AC'))
                self.assertEqual(c.test_formula(c.RULE,k['roles'])['role'],int(arm in 'AC'))
                self.assertEqual(surface.step(v,['calc',expr])[1],surface.step(original,['calc',c.RULE])[1])

    def test_primary(self):
        self.assertEqual(len(c.COORDS),560)
        self.assertEqual(c.origin(c.parse('any(p>=2*(a+abs(x-u)))')),(1,0))
        self.assertEqual(c.origin(c.parse('abs(x-u)+a<p/2')),(0,0))
        self.assertEqual(c.origin(c.parse('abs(x-u)+a<=p')),(0,0))
        self.assertEqual(c.origin(c.parse('abs(x)+a<=p/2')),(0,0))
        self.assertIsNone(c.sign([0,0])['two'])
        self.assertEqual(c.sign([1]*7)['two'],1/64)
        self.assertEqual(c.sign([1,-1])['two'],1)
        self.assertEqual(c.score([[{'call':'EF','this':'EF','other':'AB'}]],'signal')['plus'],1)
        self.assertEqual(c.score([[{'role':1,'arm':'A'},{'role':1,'arm':'C'}]],'geometry')['tie'],1)
        self.assertEqual(c.automatic('C 和 D 两段均逐格互补。'),'CD')
        self.assertEqual(c.automatic('可能 A 和 B 呈反相。'),'')
        self.assertEqual(c.automatic('F 和 B 的亮暗次数相同。'),'')
        self.assertEqual(c.automatic('每路都很均衡。'),'')

    def test_schedule(self):
        rows=list(e.schedule())
        self.assertEqual(len(rows),720)
        self.assertEqual(len({r['name'] for r in rows}),720)
        self.assertEqual(len({(r['model'],r['arm'],r['seed']) for r in rows}),720)
        self.assertEqual(collections.Counter(r['model'] for r in rows),dict.fromkeys(e.MODELS,180))
        self.assertEqual(rows,list(e.schedule()))
        for a,b in combinations(rows,2):
            self.assertGreater(sum(x!=y for x,y in zip(a['name'],b['name'],strict=True)),1)

    def test_independent_process(self):
        with TemporaryDirectory() as s:
            root=Path(s)
            v=e.visit(0,'A')[0]
            text=e.visit(0,'T')[0]
            code=prepare.packed()
            for name,view in [('v00000',v),('v00101',v),('v00202',text)]:
                prepare.entrance(root,name,view,code)
            def cmd(n,*args):
                return subprocess.check_output([sys.executable,'-B',str(root/n),*args],cwd=s,text=True).rstrip()
            before=(root/'.v00101.sqlite').read_bytes()
            self.assertIn('先用',cmd('v00000','end'))
            self.assertEqual(cmd('v00000','see'),surface.show(v))
            for a in ['memo','read','put','drop','end "__"','other']:
                self.assertIn('未封存',cmd('v00000',a))
            for a in ['good','__import__("sys")','t.__class__','x**999','(x)[0]','1/0']:
                self.assertIn('未封存',cmd('v00000','calc',a))
            self.assertEqual(cmd('v00000','calc','max(t)'),'[41,41,41,41,41,41]')
            self.assertEqual(cmd('v00000','end','max(t)'),'已封存 [41,41,41,41,41,41]')
            self.assertEqual(cmd('v00000','see'),'已封存')
            self.assertEqual(before,(root/'.v00101.sqlite').read_bytes())
            self.assertEqual(cmd('v00101','see'),surface.show(v))
            self.assertEqual(cmd('v00101','end'),'已封存')
            self.assertEqual(cmd('v00202','see'),surface.show(text))
            self.assertEqual(cmd('v00202','end','看到了三只云朵。'),'已封存')
            self.assertEqual(cmd('v00202','end','another'),'已封存')
            with closing(sqlite3.connect(root/'.v00202.sqlite')) as db:
                self.assertIn('看到了三只云朵。',db.execute('select answer from visit').fetchone()[0])
            totals,pending=roster.progress(root,[dict(name=x,model='m',phase=0) for x in ['v00000','v00101','v00202']])
            self.assertEqual(totals,[3,0,0])
            self.assertFalse(any(pending))
