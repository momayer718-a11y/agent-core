from contextlib import closing, redirect_stdout
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from . import panel,material,host


def fake():
    book=[]
    for i in material.DESKS:
        times=[]
        for tick in host.TIMES:
            kind='GL'[tick%2]
            data=material.sample(kind,i,tick)[:1]
            times.append(dict(kind=kind,rows=data,key=[0] if 4<=tick<=10 else None))
        book.append(dict(start={'m0':['m','3 5 ?']},times=times))
    return book


def fillfolder(tmp,do_work=False,book=None,script=None):
    folder=Path(tmp).resolve()
    src=fake() if book is None else book
    (folder/'board.json').write_text(panel.dump(src))
    with redirect_stdout(StringIO()):
        host.advance(folder,10)
        for t in host.TIMES:
            with closing(host.connect(folder,'rw')) as db,db:
                for k,i,g,p,initial in list(db.execute('select token,room,arm,view,initial from calls where tick=?',(t,))):
                    v=json.loads(p)
                    items=json.loads(initial)
                    ops=[['see']]
                    if do_work and t==3:
                        ops.append(['memo','mk','ok'])
                    if do_work and t==4 and g in 'WR':
                        ops.append(['put','tmp','sum(t)'])
                    if do_work and t==5 and g=='W':
                        ops.append(['calc','tmp'])
                    ops.append(['end'])
                    if script is not None:
                        ops=[['see'],*script(i,t,g,v)]
                    for argv in ops:
                        items,msg,out,detail=panel.step(v,items,argv)
                        db.execute('insert into ops(token,cmd,reply,detail) values (?,?,?,?)',
                                  (k,panel.dump(argv),msg,panel.dump(detail)))
                    if out is None:
                        raise AssertionError('synthetic script did not seal')
                    db.execute('update calls set desk=?,answer=?,attempts=? where token=?',
                               (panel.dump(items),panel.dump(out),len(ops),k))
            t0,_,pending,done=host.progress(folder)
            assert not pending and t0==t
            if t<12:
                with closing(host.connect(folder,'rw')) as db,db:
                    history={(i,u,g):json.loads(state) for i,u,g,state in
                             db.execute('select room,tick,arm,desk from calls')}
                    db.execute('update clock set closed=1 where tick=?',(t,))
                (folder/'gate').rename(folder/'private'/f'closed-{t}')
                host.prepare(folder,t+1,src,history)
            else:
                host.advance(folder,10)
    return folder


class Surface(unittest.TestCase):
    def setUp(self):
        self.v=material.panel('L',material.sample('L',3,3),True)
    def test_compose(self):
        steps=[['put','raw','tapped'],['put','paid','sum(raw)'],['put','x1','sum(taken*(6*good-3))-first(fee)-paid'],['end','x1']]
        desk={}
        for cmd in steps:
            desk,msg,out,info=panel.step(self.v,desk,cmd)
        self.assertEqual(info['used'],['raw','paid','x1'])
        rows=material.sample('L',3,3)
        self.assertEqual(out['answer'],[material.check_ledger(v) for v in rows])
        for i in range(3):
            broken=dict(desk)
            del broken[steps[i][1]]
            self.assertEqual(panel.step(self.v,broken,['end','x1'])[-1]['action'],'reject')
    def test_syntax(self):
        for code in ['f.attr','open("x")','[1,2]','1**99','t[0]','lambda:1','1<<8','f(a=2)',
                     't/0','1e99','t**t','__import__("os")','(x:=1)','abs(a,b)']:
            self.assertEqual(panel.step(self.v,{},['calc',code])[-1]['action'],'reject')
        cyclic={'u1':['f','v1'],'v1':['f','u1']}
        self.assertEqual(panel.step(self.v,cyclic,['calc','u1'])[-1]['action'],'reject')
        self.assertIn('pending',panel.step(self.v,{},['put','x1','other'])[-1])
        self.assertEqual(panel.step(self.v,{},['end'])[2],{'answer':None})
    def test_fork(self):
        book=fake()
        for i in material.DESKS:
            for t in range(4,11):
                self.assertEqual(host.parent(i,t,'R'),(i,3,'P'))
                w,r,q=(host.view(book,i,t,x) for x in 'WRQ')
                self.assertEqual(w,r)
                self.assertEqual({**w,'request':''},q)
            self.assertEqual(len({host.model(i,t) for t in range(4)}),4)
        self.assertEqual(len({host.name(*k) for t in host.TIMES for k in host.roster(t)}),580)
    def test_full(self):
        with TemporaryDirectory() as tmp:
            folder=fillfolder(tmp,True)
            history,log=host.audit(folder)
            self.assertEqual(len(log),580)
            self.assertIn('tmp',history[0,5,'W'])
            self.assertNotIn('tmp',history[0,5,'R'])
            self.assertIn('mk',history[0,12,'Q'])
            with closing(host.connect(folder,'rw')) as db,db:
                db.execute("update ops set reply='???' where seq=1")
            with self.assertRaises(ValueError):
                host.audit(folder)
