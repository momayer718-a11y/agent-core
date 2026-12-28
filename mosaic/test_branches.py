"""Control invariants and an actual disposable SQLite session, no model calls."""
from collections import Counter
from contextlib import closing, redirect_stdout
from io import StringIO
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from . import cut, fog, host, measure, rename, repeat, tide, tide_stats


class Branches(unittest.TestCase):
    def test_fresh_panels(self):
        panels={}
        for k,i,a,m,p in repeat.inputs():
            self.assertEqual(set(p.view),{'surface','want'})
            self.assertEqual([len(x) for x in [p.marked,p.target,p.correct]],[8]*3)
            self.assertEqual(len(p.target&p.marked&p.correct),2)
            cells=Counter((x,y,j in p.marked,j in p.correct)
                          for j,(x,y,v) in enumerate(p.view['surface'],1))
            self.assertEqual(len(cells),16)
            self.assertEqual({j for j,row in enumerate(p.view['surface'],1) if row[-1]!='·'},p.marked)
            panels[i,a]=p
        for i in host.ISLANDS:
            x,y=panels[i,'Lx'],panels[i,'Ly']
            self.assertEqual(x,panels[i,'other'])
            self.assertEqual(x.correct,y.correct)
            self.assertEqual(x.marked,y.marked)
            self.assertEqual(len(x.target&y.target),4)
        self.assertEqual(len(panels),36)

    def test_status_and_rewrite(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp).resolve()/'repeat'
            with redirect_stdout(StringIO()):
                repeat.prepare(path)
            k,*_=next(repeat.inputs())
            def run(*choice):
                return subprocess.check_output([sys.executable,'-B',str(path/'gate'/k),*choice],text=True)
            self.assertIn('旧标记',run('see'))
            self.assertIn('未封存',run(*['1']*8))
            self.assertIn('旧标记',run('see'))
            self.assertIn('已封存 1 2 3 4 5 6 7 8',run(*map(str,range(1,9))))
            self.assertEqual(run(*map(str,range(9,17))).strip(),'已封存')
            self.assertEqual(run('see').strip(),'已封存')
            with closing(host.open_db(path,True)) as db:
                self.assertEqual(db.execute('SELECT result FROM decisions WHERE lane=?',(k,)).fetchone()[0],
                                 json.dumps(list(range(1,9))))
                with db:
                    db.execute('UPDATE decisions SET args=?,result=? WHERE result IS NULL',
                               (json.dumps(list(map(str,range(1,9)))),json.dumps(list(range(1,9)))))
            self.assertEqual(len(repeat.read(path)),36)
            with closing(host.open_db(path,True)) as db:
                with db:
                    db.execute("UPDATE decisions SET input='{}' WHERE lane=?",(k,))
            with self.assertRaises(ValueError):
                repeat.read(path)

    def test_tide_all_overlap_sizes(self):
        for i in host.ISLANDS:
            for size in range(9):
                v=list(range(8))
                z=list(range(size,size+8))
                p={(i,2,'Y'):v,(i,2,'T'):z[::-1]}
                c=tide.coast(i,p)
                self.assertEqual(len(c.probes),4)
                same=size in (0,8)
                y,t,u=(tide.view(i,3,a,c,None) for a in 'ytu')
                self.assertEqual(sum(aa!=bb for aa,bb in zip(y['table'],t['table'])),0 if same else 2)
                self.assertEqual([a[:2] for a in y['table']],[a[:2] for a in t['table']])
                self.assertTrue(all(a[-1]=='·' for a in u['table']))
                for panel in [y,t]:
                    self.assertEqual(Counter(a[-1] for a in panel['table']),{'·':12,'阳':2,'阴':2})
                self.assertEqual(c.truth['y']==c.truth['t'],same)
                ids=host.addresses(i,4)
                before=tide.view(i,4,'r',c,{})
                for choice in [v,z]:
                    obs=tide.view(i,4,'y',c,{(i,3,'y'):choice})
                    self.assertEqual(set(obs),{'table'})
                    self.assertEqual({ids[j] for j,row in enumerate(obs['table']) if row[-1]=='·'},set(choice))
                    self.assertEqual(tide.view(i,4,'r',c,{(i,3,'y'):choice}),before)
        self.assertEqual(tide_stats.contrast({'y':[16,8],'t':[8,16]}),8)
        self.assertEqual(tide_stats.contrast({'y':[10,8],'t':[10,8]}),0)

    def test_entry_scope(self):
        for entry in (tide.portal(),fog.portal()):
            compile(entry,'gate','exec')
            self.assertNotIn(b'def coast',entry)
            self.assertNotIn(b'from .',entry)
            self.assertNotIn(b'random_holes',entry)
        self.assertNotIn('沙色',fog.portal().decode())
        self.assertEqual(tide.portal().decode().replace('沙色  ',''),fog.portal().decode())

    def test_ids_and_unchanged_echo(self):
        data={}
        for i in host.ISLANDS:
            for a in host.ARMS:
                data[i,1,a]=host.rng('test',a,i).sample(host.SITES,16)
                data[i,2,a]=data[i,1,a][:8]
            for a in 'ytu':
                data[i,3,a]=host.rng('test2',a,i).sample(host.SITES,8)
        ids=[host.lane(i,g,a) for g in (0,1,2) for i,a in host.order(g)]
        ids.extend(k[0] for k in cut.inputs(data))
        ids.extend(k[0] for k in repeat.inputs())
        for g in (3,4):
            ids.extend(k[0] for k in tide.inputs(g,data,data))
        for k,i,a,m,v in fog.inputs(data,data):
            ids.append(k)
            panel=tide.view(i,4,a,tide.coast(i,data),data)
            self.assertEqual(v['table'],[row[1:] for row in panel['table']])
        ids.extend(host.lane(n,6,a) for n in rename.SEEDS for a in 'uy')
        self.assertEqual((len(ids),len(set(ids))),(396,396))

    def test_polarity_and_wrong_utility(self):
        v=[1,-1]*8
        w=[-x for x in v]
        self.assertEqual(measure.raw(v,w,host.SITES),0)
        self.assertEqual(measure.fit(v,w,host.SITES),16)
        self.assertEqual(measure.generalize(v,w),8)

    def test_rename(self):
        truth=measure.marks(list(range(8)))
        for k in range(9):
            case=list(range(k,k+8))
            fitness,pairs=rename.score(case,truth)
            self.assertEqual(fitness,8+abs(2*k-8))
            self.assertEqual(pairs,k*(k-1)+(8-k)*(7-k))
        data={(rename.ORIGIN,3,'u'):list(range(2,10))}
        for n in rename.SEEDS:
            order=rename.ids(n,data)
            self.assertEqual(sorted(order),list(host.SITES))
            for half in (order[:8],order[::2]):
                self.assertEqual(len(set(half)&set(range(2,10))),4)
