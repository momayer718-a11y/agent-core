"""Small counterexamples for the local storage and tool audit, all in temporary directories."""
import json,shlex,sqlite3,unittest
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory

from . import desktop,history,prepare,surface,departures,activity
from .environments import visit,digest,dump


class Trace(unittest.TestCase):
    def test_timeline(self):
        visits=[dict(name=str(i),position=i,phase=i//4) for i in range(5)]
        def event(i,kind):
            return dict(n=str(i),kind=kind)
        events=[event(0,'started'),event(1,'started'),event(1,'completed'),event(1,'interacted'),
                event(2,'started'),event(0,'completed'),event(3,'started'),event(2,'completed'),
                event(1,'completed'),event(3,'completed'),event(4,'started'),event(4,'completed')]
        z=activity.timeline(visits,events)
        self.assertEqual(z['peak'],3)
        self.assertEqual(z['resumed'],1)
        for a,b in [(0,1),(5,6),(9,10)]:
            wrong=events[:]
            wrong[a],wrong[b]=wrong[b],wrong[a]
            with self.assertRaises(ValueError):
                activity.timeline(visits,wrong)
        with self.assertRaises(ValueError):
            activity.timeline(visits,events[:-1])

    def setUp(self):
        temp=TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.gate=Path(temp.name)
        self.code=prepare.packed()
        self.v,self.secret=visit(5,'B')
        self.key='v05702'
        self.port=self.gate/self.key
        self.db=self.gate/('.'+self.key+'.sqlite')
        self.case=dict(name=self.key,view=digest(self.v),first=digest(surface.show(self.v)),
                       key=self.secret,phase=0,model='fixture')
        prepare.entrance(self.gate,self.key,self.v,self.code)
        x=self.secret['roles']['x']
        self.actions=[['see'],['sense','1',x],['sense','2',x],['calc','sum(x)'],['end']]
        self.invocations=[]
        for j,cmd in enumerate(self.actions):
            msg=surface.submit(self.port,cmd)
            words=['python3','-B',str(self.port),*cmd]
            script=shlex.join(['/bin/zsh','-lc',shlex.join(words)])
            self.invocations.append(dict(status='completed',exit=0,command=script,lab=True,clipped=False,
                                         output=msg+'\n',id='event'+str(j)))
        self.row=self.read()

    def read(self):
        return history.check_one(self.gate,self.case,self.code,(self.v,self.secret))

    def run_check(self,items):
        a=dict(model='fixture',name=self.key,turns=[dict(commands=items)])
        return desktop.reconcile(a,self.row,str(self.gate))

    def test_original(self):
        stats,diff=self.run_check(self.invocations)
        self.assertEqual(diff,[])
        self.assertEqual(stats['accounted'],5)
        self.assertEqual(self.read()['seal'],self.row['seal'])
        self.assertEqual(self.row['answer']['mode'],'empty')

    def test_tamper(self):
        with closing(sqlite3.connect(self.db)) as db,db:
            db.execute("update ops set msg='[1]' where seq=4")
        with self.assertRaises(ValueError):
            self.read()

    def test_mutated_gate(self):
        self.port.write_bytes(self.code+b'\n')
        with self.assertRaises(ValueError):
            self.read()

    def test_substitute(self):
        ent=self.invocations
        self.assertTrue(self.run_check(ent[:-1])[1])
        altered=dict(ent[1],command=ent[1]['command'].replace(self.key,'v07571'))
        self.assertNotEqual(ent[1]['output'],ent[2]['output'])
        for broken in (altered,dict(ent[1],output=ent[2]['output']),dict(ent[1],lab=False),
                       dict(ent[1],clipped=True),dict(ent[1],status='failed')):
            self.assertTrue(self.run_check([ent[0],broken]+ent[2:])[1])

    def test_parallel(self):
        e=self.invocations
        stats,diff=self.run_check([e[0],e[2],e[1],*e[3:]])
        self.assertEqual(diff,[])
        self.assertEqual(stats['reordered'],1)
        self.assertTrue(self.run_check([e[0],e[1],e[2],e[4],e[3]])[1])
        joined='\n'.join(shlex.split(t['command'])[2] for t in e[1:3])
        joint=dict(e[1],output=e[1]['output']+e[2]['output'],command=shlex.join(['/bin/zsh','-lc',joined]))
        self.assertEqual(self.run_check([e[0],joint,*e[3:]])[1],[])
        mixed=dict(joint,command=shlex.join(['/bin/zsh','-lc',joined+'\nwhoami']))
        self.assertTrue(self.run_check([e[0],mixed,*e[3:]])[1])

    def test_shell_error(self):
        rec=dict(self.invocations[3],exit=1,status='failed',output='zsh:1: no matches found: sum(t)\n',
                 command=shlex.join(['/bin/zsh','-lc','python3 -B '+str(self.port)+' calc sum(t)']))
        stats,diff=self.run_check([self.invocations[0],rec,*self.invocations[1:]])
        self.assertEqual(diff,[])
        self.assertEqual(stats['errors'],1)
        self.assertTrue(self.run_check([dict(rec,output='anything'),*self.invocations])[1])

    def test_shifted_entry(self):
        # A proposed trace cannot lose an original starting event or gain extra operations.
        self.assertTrue(self.run_check([self.invocations[1],*self.invocations])[1])
        self.assertTrue(self.run_check([*self.invocations,self.invocations[1]])[1])

    def test_off_panel_command_not_silently_accepted(self):
        (self.gate/'results').mkdir()
        def entry(line):
            script=shlex.join(['/bin/zsh','-lc',"python3 - <<'PY'\n"+line+"\nPY"])
            return dict(status='completed',exit=0,command=script,lab=True,clipped=False,
                        local=False,output='1\n',id='outside')
        extra=entry('print(sum([0,1]))')
        calls=[self.invocations[0],extra,*self.invocations[1:]]
        self.assertTrue(self.run_check(calls)[1])
        record=dict(id='one',model='fixture',name=self.key,turns=[dict(commands=calls)])
        self.assertEqual(departures.documented(self.gate,record),{})
        departures.attest(self.gate,record,[(0,1)])
        log=departures.documented(self.gate,record)
        stats,failures=desktop.reconcile(record,self.row,str(self.gate),log)
        self.assertEqual(failures,[])
        self.assertEqual(stats['out_of_scope_python'],1)
        extra['output']='different'
        with self.assertRaises(ValueError):
            departures.documented(self.gate,record)
        for not_permitted in ['import os','unknown()','print(1)\nPY\nprint(2)','x.other()']:
            with self.assertRaises(ValueError):
                departures.local_python(entry(not_permitted))

    def test_scope_event_requires_separate_evidence(self):
        (self.gate/'receipts').mkdir()
        (self.gate/'results').mkdir()
        r=dict(name=self.key,lab=True,effort='medium',model='fixture',id='participant_id',
               turns=[dict(commands=self.invocations)],other=['mcpToolCall'])
        (self.gate/'receipts'/(self.key+'.json')).write_text(dump(r))
        with self.assertRaises(ValueError):
            desktop.read_visit(self.gate,self.key)
        extra=dict(name=self.key,id=r['id'],all=['s']+[v['id'] for v in self.invocations],
                   calls=[dict(id='s',server='cua_repl',tool='js',code='await cua.getState();',status='completed')])
        file=self.gate/'results'/('exception-'+self.key+'.json')
        file.write_text(dump(extra))
        items=desktop.read_visit(self.gate,self.key)
        status,_=desktop.reconcile(items,self.row,str(self.gate))
        self.assertEqual(status['out_of_scope_inventory'],1)
        extra['calls'][0]['code']='unknown action'
        file.write_text(dump(extra))
        with self.assertRaises(ValueError):
            desktop.read_visit(self.gate,self.key)

    def test_parent_retry_and_other_contact(self):
        (self.gate/'receipts').mkdir()
        files=self.gate/'results'
        files.mkdir()
        a=dict(name=self.key,lab=True,effort='medium',model='fixture',id='visitor',
               turns=[dict(commands=self.invocations[:1]),dict(commands=self.invocations[1:])],
               other=['subAgentActivity'])
        (self.gate/'receipts'/(self.key+'.json')).write_text(dump(a))
        (files/'host-id.json').write_text(dump({'threadId':'host'}))
        contact=files/('interaction-'+self.key+'.json')
        event={'kind':'interacted','from':'host','path':'/root','turn':0}
        envelope={'name':self.key,'id':'visitor','entries':[event]}
        contact.write_text(dump(envelope))
        record=desktop.read_visit(self.gate,self.key)
        stats,errors=desktop.reconcile(record,self.row,str(self.gate))
        self.assertEqual(errors,[])
        self.assertEqual(stats['retried'],1)
        self.assertEqual(stats['host_interaction_marker'],1)
        self.assertEqual(stats['out_of_scope_inventory'],0)
        event['from']='another visit'
        contact.write_text(dump(envelope))
        with self.assertRaises(ValueError):
            desktop.read_visit(self.gate,self.key)
