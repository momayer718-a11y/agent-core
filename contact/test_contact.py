"""Synthetic fixtures only. Never opens a participant archive or a network connection."""
import contextlib
from io import StringIO
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from . import host, port, world


def histories():
    return [dict(good=[0,1,4,5,8,9,12,13],other=[0,1,2,3,8,9,10,11],M=list(range(8)))
            for _ in world.ISLES]


def fill(folder, idle=False):
    with contextlib.closing(host.connect(folder,'rw')) as db,db:
        rows = db.execute('SELECT token,panel,target,state FROM seats WHERE receipt IS NULL').fetchall()
        for k,v,t,s in rows:
            state=json.loads(s)
            for words in (['see'], ['pass'] if idle else ['wire','A']):
                state,msg,result=port.step(json.loads(v),json.loads(t),state,words)
                db.execute('INSERT INTO events(token,argv,reply) VALUES(?,?,?)',(k,port.dump(words),msg))
            db.execute('UPDATE seats SET state=?,receipt=? WHERE token=?',
                       (port.dump(state),port.dump(result),k))


class Check(unittest.TestCase):
    def test_contact(self):
        trace = [set(range(n)) for n in [0,5,6,8]]
        self.assertEqual(world.touch(set(range(8)),trace),{2,3})
        self.assertEqual(world.touch(set(),trace),set())
        self.assertEqual(world.touch(set(range(8)),[trace[-1]]*4),set(range(4)))

    def test_prices_and_view(self):
        h=histories()
        for i in world.ISLES:
            self.assertEqual(sum(world.manual_fee(i,'A',j) for j in world.PLATES),8)
            for j in world.PLATES:
                a,x=world.setup(h,{},('A',i,j))
                d,y=world.setup(h,{},('D',i,j))
                self.assertEqual(a.pop('fee')+d.pop('fee'),4)
                self.assertEqual((a,x),(d,y))
                self.assertEqual(len(set(a['lamps'])),16)
                self.assertEqual(sum((int(p) in x)!=(ink=='+') for p,ink in a['ink'].items()),1)

    def test_closed_experiment(self):
        for idle in [False,True]:
            with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(StringIO()):
                folder=Path(tmp).resolve()
                (folder/'memory.json').write_text(port.dump(histories()))
                host.dispatch(folder,start=True)
                script=next((folder/'gate').iterdir())
                def run(*args):
                    return subprocess.check_output([sys.executable,'-B',str(script),*args],text=True)
                self.assertIn('灯号',run('see'))
                self.assertIn('未封存',run('tap','-5'))
                self.assertIn('未封存',run('wire','Ad'))
                self.assertIn('触感',run('tap','1','5'))
                self.assertIn('已封存',run('pass' if idle else 'wire',*(() if idle else ('AB',))))
                self.assertEqual(run('see').strip(),'已封存')
                for _ in range(4):
                    fill(folder,idle)
                    host.dispatch(folder)
                    if host.progress(folder)[1]:
                        break
                _,d,_=host.audit(folder)
                self.assertEqual(len(d),304)
                with contextlib.closing(host.connect(folder,'rw')) as db,db:
                    db.execute("UPDATE events SET reply='tampered' WHERE id=1")
                with self.assertRaises(ValueError):
                    host.audit(folder)
