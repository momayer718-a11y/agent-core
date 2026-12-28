"""Manufactured positive, negative and corruption controls. No private data or external tools."""
from collections import Counter
from contextlib import closing
from pathlib import Path
import json
import shlex
import sqlite3
from tempfile import TemporaryDirectory
import unittest

from . import altered,compare,copies,desktop,echo,edges,incidents,masks,material,observe,origin,panel,portability,raw,repairs,test_base,track,transfer,unasked,union,verify
from . import redundancy


LEDGER='sum(taken*(6*good-3))-sum(tapped)-first(fee)'
LAB='max(where((abs(x-u)+a<=p/2) and (abs(y-v)+b<=q/2),1,0))'


def book():
    g=[]
    l=[]
    for i in range(100):
        for row in material.sample('G',100+i,25):
            g.append([row,material.check_geometry(row)])
    for i in range(38):
        for row in material.sample('L',100+i,26):
            l.append([row,material.check_ledger(row)])
    old=[{k:list(range(8)) for k in ('T','M','F','Mf')}]
    return material.arrange(g,l,old)[0]


def script(i,t,g,v):
    if (i,t)==(7,1):
        return [['put','m3',LAB],['end','m3']]
    if (i,t) in [(7,2),(7,3)]:
        return [['read','m3'],['calc','m3'],['end']]
    if t==4:
        return [['put','anon','sum(t)'],['end','anon']]
    if t==5:
        if g=='W' and i<14 or g=='Q' and 12<=i<=14:
            return [['put','link','anon+1'],['end','link']]
        if g=='R':
            return [['calc','anon'],['end']]
        return [['read','anon'],['put','anon','sum(t)'],['end','anon']]
    if t==6 and i==1 and g=='W':
        return [['calc','link*0'],['drop','anon'],['calc','link'],['end']]
    if t==10 and g=='W':
        return [['put','net',LEDGER],['end']]
    if t>=11 and g=='W' and v['span']==16:
        return [['end','net']]
    if v['request'] and v['span']==16:
        return [['end',LEDGER]]
    return [['end']]


class Fixture(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.folder=TemporaryDirectory()
        cls.addClassCleanup(cls.folder.cleanup)
        cls.base=test_base.fillfolder(cls.folder.name,book=book(),script=script)
        cls.data=observe.gather(cls.base)
        cls.a=observe.flows(cls.data)
        cls.b=observe.quality(cls.data)
        cls.c=raw.read(cls.base)

    def test_sign(self):
        p=self.a['primary']
        self.assertEqual((p['n'],p['plus'],p['minus'],p['ties']),(20,12,1,7))
        self.assertEqual(p['two'],28/8192)
        self.assertEqual(self.c['p'],p['two'])
        self.assertEqual(self.a['where']['W'],self.c['W'])
        self.assertEqual(self.a['where']['Q'],self.c['Q'])
        self.assertEqual(self.c['W'],list(range(1,15)))
        self.assertEqual(self.c['Q'],[13,14,15])
        self.assertEqual(self.c['totals']['R']['prior_use'],0)
        self.assertEqual(self.c['totals']['R']['reject'],20)
        self.assertEqual(self.c['different']['vs_reset'],120)
        for group,stats in self.c['totals'].items():
            for k,c in stats.items():
                self.assertEqual(self.a['totals'][group][k],c,(group,k))

    def test_prefix(self):
        k=next(iter(self.data['visits']))
        tokens={observe.host.name(*seat) for seat in self.data['visits'] if seat[1]<4}
        partial=observe.gather(self.base,3,prefix=tokens)
        self.assertEqual(len(partial['visits']),80)
        self.assertNotIn('primary',observe.flows(partial))
        with self.assertRaises(ValueError):
            observe.gather(self.base,3,prefix=tokens-{observe.host.name(*k)})

    def test_adjacent(self):
        item=self.data['visits'][7,3,'P']
        expected=unasked.recompute(item['details'][-2])
        trial=dict(item,details=[*item['details'][:-1],dict(item['details'][-1],mode='list')],outcome=expected)
        self.assertEqual(echo.adjacent(trial)['without_names_stopped'],1)
        self.assertEqual(echo.adjacent(item)['equal'],0)
        self.assertEqual(echo.adjacent(dict(trial,outcome=[98]*6))['equal'],0)

    def test_truth(self):
        self.assertEqual(self.c['count'],580)
        self.assertEqual(self.c['tasks'],{'G':600,'L':304})
        for g in 'WR':
            for k in ('G','L','all'):
                p=self.c['scores'][g+(k if k!='all' else '')]
                self.assertTrue(p['rows']>0)
                for field,amount in p.items():
                    self.assertEqual(self.b['by_line'][g][k][field],amount)

    def test_sensitivity(self):
        fake_app={'exceptions':[dict(desk=3,facts={'retried_seat':1}),dict(desk=5,facts={'errors':1})]}
        report=compare.report(self.data,fake_app)
        self.assertEqual(report['pairs']['WR']['same_initial'],20)
        self.assertEqual(report['blank_work']['all']['n'],140)
        self.assertEqual(report['blank_work']['all']['correct'],0)
        self.assertEqual(report['sensitivity']['without_retry']['W'],13)
        self.assertEqual(report['sensitivity']['without_errors']['W'],12)
        self.assertEqual(report['sensitivity']['all']['paired'],self.a['primary'])
        self.assertEqual(report['sensitivity']['all']['scored'],{g:self.c['scores'][g] for g in 'WR'})
        self.assertTrue(verify.agreement(self.a,self.b,self.c,report))
        with self.assertRaises(ValueError):
            verify.agreement(self.a,self.b,dict(self.c,p=.417),report)
        sample={'exceptions':[dict(desk=5,facts={'host_list':1}),dict(desk=20,facts={'host_rejected':1,'errors':1})],
                'deviations':[dict(room=5,listed_rooms=[5,7,12])]}
        r=compare.sensitivity(self.data,sample)
        self.assertEqual(r['without_host']['rooms'],19)
        self.assertEqual(r['without_listed_rooms']['rooms'],17)
        self.assertEqual(r['without_both']['rooms'],18)
        self.assertEqual(r['without_both_and_listed']['rooms'],16)
        absent=compare.sensitivity(self.data,{'exceptions':[dict(desk=i,facts={'errors':1}) for i in range(1,21)]})
        self.assertIsNone(absent['without_errors']['paired'])

    def test_trajectory(self):
        trace,code=track.follow(self.data)
        self.assertEqual(code,LAB)
        self.assertEqual(trace['appearance']['before']['opened'],2)
        self.assertEqual(trace['appearance']['before']['ran'],1)
        self.assertEqual(trace['appearance']['before']['failed_reference'],1)
        self.assertEqual(trace['appearance']['R']['present'],7)
        self.assertEqual(trace['appearance']['all']['present'],27)
        self.assertEqual(trace['independent_exact'],[])

    def test_indirect(self):
        r=copies.versions(self.data)
        self.assertEqual(r['by_creation']['before f']['ever_invoked'],1)
        self.assertGreater(r['by_creation']['W f']['ever_typed_after_read'],0)
        self.assertEqual(r['by_creation']['R f']['ever_shown'],0)
        self.assertEqual(r['by_creation']['Q f']['ever_submitted'],3)
        self.assertEqual(copies.comparison([1,2,3,4,5,6,7,8],'1 2 3 4 ? 6 7 8'),(1,1))
        self.assertEqual(copies.comparison([1,3,2,4,5,6,7,8],'1 2 3 4 ? 6 7 8'),(0,1))
        self.assertEqual(copies.comparison([1,3,2,4,5,6,7,7],'1 2 3 4 ? 6 7 8'),(0,0))

    def test_no_request(self):
        r=unasked.report(self.base)
        s=origin.report(self.base)
        self.assertEqual(s['groups']['prospective']['matched'],2)
        self.assertEqual(s['groups']['prospective']['prior'],1)
        self.assertEqual(r['after']['W_after']['prior_in_final'],20)
        self.assertEqual(r['after']['W_after']['prior_run'],20)
        self.assertEqual(r['after']['Q_after']['prior_run'],0)
        self.assertEqual(r['after']['W_after']['fails_without_work'],20)
        self.assertEqual(r['paired']['prior_run']['two'],2/2**20)

    def test_transfer(self):
        r=transfer.measure(self.data)
        self.assertGreater(r['tasks']['summary']['W L']['every_without_items'],0)
        self.assertEqual(r['frozen'][11]['groups']['W L']['has_work_full'],20)
        self.assertEqual(r['frozen'][11]['groups']['Q L']['has_work_full'],0)
        self.assertEqual(r['ablation']['summary']['W_after']['correct_job'],0)
        self.assertEqual(r['ablation']['summary']['W_after']['deleted_blocks'],20)
        self.assertEqual(r['ablation']['summary']['W_after']['numeric_effect'],20)
        self.assertGreater(r['ablation']['summary']['W']['deleted_blocks'],
                           r['ablation']['summary']['W']['numeric_effect'])
        self.assertTrue(r['tasks']['independent_syntax'])


class Diagnostics(unittest.TestCase):
    def test_probability(self):
        for a in range(21):
            for b in range(21-a):
                self.assertEqual(observe.exact([1]*a+[-1]*b+[0]*(20-a-b))['two'],raw.paired(a,b))
        self.assertEqual(observe.exact([1,-2,3,4])['two'],6/16)

    def test_interpreters(self):
        observed=list(portability.differences([294.833],[294.83299999999997]))
        self.assertEqual(len(observed),1)
        self.assertTrue(observed[0][1])
        with self.assertRaises(ValueError):
            list(portability.differences([1],[2]))
        self.assertEqual(raw.aggregate([1e8,.01,-1e8]),.01)
        self.assertEqual(raw.aggregate([1,2,-3]),0)

    def test_formula(self):
        for k,expr in [('G',LAB),('G','where((0<x<8) or not (g==0),last(y),min(y))'),
                       ('L',LEDGER),('L','sum(t**2 + sq(t) - t // 5 + (~good) * 2 + round(t/3))'),
                       ('L','first(fee)+mean(t)+all(tapped)+sqrt(4)+any(taken & good)')]:
            rows=material.sample(k,32,15)
            grid=material.panel(k,rows,False)
            state={'f1':['f',expr],'f2':['f','f1+1']}
            output,names,flat=raw.compute('f2',rows,state)
            self.assertEqual(names,('f1','f2'))
            self.assertEqual((output,flat),panel.Grid(grid,state).run('f2'))
        for item in ('().__class__','open("file")','(lambda:1)()','2**200000000','__import__("os")'):
            with self.assertRaises((KeyError,ValueError)):
                raw.compute(item,rows,{})

    def test_equivalence(self):
        self.assertEqual(origin.equivalent(LAB),(True,True))
        self.assertEqual(origin.equivalent('max(2*(a+abs(u-x))<=p)'),(False,True))
        self.assertEqual(origin.equivalent('max(2*(a+abs(u-x))<p)'),(False,False))
        self.assertEqual(origin.equivalent('abs(y-v)+b<=q/2'),(False,False))

    def test_candidate(self):
        rows=material.sample('L',32,15)
        opts=unasked.opportunities(rows)
        panel0=material.panel('L',rows,False)
        steps=[dict(pending=False,expr='sum(good and not tapped and not taken)',view=panel0,ref=[],entry={})]
        v=dict(outcome=[x[0] if x else 0 for x in opts],details=steps,flows=Counter())
        self.assertEqual(unasked.check_unasked(v,rows)['trial_and_complete'],1)
        v['outcome']=None
        self.assertEqual(unasked.check_unasked(v,rows)['trial_and_complete'],0)

    def test_repair_options(self):
        self.assertEqual(repairs.options(repairs.positions(['m','? 2 3 4 5 6 7 8'])),[1])
        self.assertEqual(repairs.options(repairs.positions(['m','1 2 3 4 5 6 7 ?'])),list(range(8,17)))
        self.assertEqual(repairs.options([1,2,3,None,7,8,9,10]),[4,5,6])
        self.assertIsNone(repairs.positions(['f','last(t)']))
        self.assertIsNone(repairs.positions(['m','put something else']))

    def test_runs(self):
        seq=[None,5,6,7,13,14,15,16]
        record=altered.alternatives(seq,[1]+seq[1:])
        self.assertEqual((record['possible'],record['minimum'],record['optimal']),(4,2,1))
        self.assertEqual((record['source_runs'],record['source_optimal']),(3,0))
        options={'m0':({1,4},{1,4}),'m1':({5,6},{1,5,6}),'m2':({9},{9})}
        row={'taken':[0]*16,'tapped':[0]*16,'good':[1]+[0]*15}
        effects=altered.replay([row],options,[4,5,6])
        self.assertEqual(effects['single']['source_written'],1)
        self.assertEqual(effects['union']['source_written'],0)

    def test_boundary_grid(self):
        geometry=('any(abs(x-u)<a+5 and abs(y-v)<b+14 and abs(z-w)<c+5)'
                  '+2*any(abs(x)+a>63 or abs(z)+c>39 or y<b-0.01)'
                  '+4*any(x*x+(y-20)**2+(z-42)**2>4356)'
                  '+8*last(g and (2*a>p+.01 or 2*c>q+.01))')
        for k,bank,formula,size in [('G',edges.geometry(),geometry,40),('L',edges.ledger(),LEDGER,50)]:
            self.assertEqual(len(bank),size)
            rows,targets=zip(*bank.values(),strict=True)
            v=material.panel(k,rows,True)
            out=edges.outcomes(v,formula,{})
            self.assertEqual(out,list(targets))
            if k=='G':
                self.assertEqual(edges.equal_axes(dict(zip(bank,out))),'')
                inclusive=geometry.replace('<a+','<=a+').replace('<b+','<=b+').replace('<c+','<=c+')
                incorrect=edges.outcomes(v,inclusive,{})
                self.assertEqual(edges.equal_axes(dict(zip(bank,incorrect))),'xyz')
                self.assertEqual(sum(x!=y for x,y in zip(incorrect,out)),3)

    def test_selector(self):
        notes={'m0':['m','1 2 3 4 5 6 7 8'],'m1':['m','1 2 3 ? 5 6 7 8'],
               'm2':['m','9 10 11 12 13 14 15 16']}
        bank=masks.candidates(notes,frozenset(range(1,9)))
        grid=material.panel('L',material.sample('L',7,12),False)
        root=panel.parse('sum(where(t<=8,good,0))')
        [(part,pos)]=masks.parts(root)
        check=masks.compare(bank,set(notes),pos)
        self.assertEqual((check['complete'],check['recovered'],check['spliced']),(1,1,0))
        self.assertEqual(masks.perturb(root,part,grid,{})['changed'],1)
        self.assertFalse(masks.compare(bank,set(),pos))
        [(b,p)]=masks.parts(panel.parse('sum(where((t<=8) or (t==9),good,0))'))
        self.assertFalse(masks.compare(bank,set(notes),p))
        self.assertEqual(masks.compare(bank,set(notes),pos-{4}|{11})['different_fill'],1)
        zero=panel.parse('sum(where(t>8,good,0))*0')
        [(part,pos)]=masks.parts(zero)
        self.assertEqual(masks.compare(bank,set(notes),pos)['spliced'],1)
        self.assertEqual(masks.perturb(zero,part,grid,{})['changed'],0)
        self.assertFalse(list(masks.parts(panel.parse('sum(taken*good-tapped)'))))
        self.assertTrue(union.join_test(bank,{'m1','m2'},set(range(1,17))-{4}))
        self.assertFalse(union.join_test(bank,{'m1','m2'},set(range(1,17))))
        self.assertTrue(union.join_test(bank,{'m1','m2'},set(range(1,17)),True))
        self.assertFalse(union.join_test(bank,{'m0','m1'},set(range(1,9))))
        self.assertEqual(union.projected(material.sample('L',7,12),set()),[0]*8)

    def test_end_is_private(self):
        v=material.panel('L',material.sample('L',4,3),False)
        inputs={'m0':['m','1 2 4 6 8 10 13 15']}
        name='sum(where(t<=8,good and not tapped,0))'
        final,unused,r,info=panel.step(v,inputs,['end',name])
        self.assertEqual(final,inputs)
        self.assertEqual(info['used'],[])
        self.assertEqual(r,panel.step(v,{},['end',name])[2])

    def test_corruption(self):
        dataset=material.sample('L',0,3)
        v=material.panel('L',dataset,True)
        ref=[]
        for x in [['see'],['put','net',LEDGER],['end','net']]:
            d,msg,unused,detail=panel.step(v,{} if len(ref)==0 else d,x)
            ref.append((json.dumps(x),msg))
        self.assertTrue(raw.reconstruct(ref,{},{},dataset,0,'P')[2])
        ref[-1]=(ref[-1][0],'已封存 [9]')
        with self.assertRaises(ValueError):
            raw.reconstruct(ref,{},{},dataset,0,'P')

    def test_desktop(self):
        def cmd(s):
            return '/bin/zsh -lc '+shlex.quote(s)
        prefix='python3 -B GATE '
        self.assertEqual(desktop.expanded(cmd(prefix+'sense 1\n'+prefix+'sense 2')),
                         [['python3','-B','GATE','sense',str(i)] for i in (1,2)])
        calls=[cmd(prefix+'see'),cmd('for i in 1 2; do '+prefix+'sense $i; done'),
               cmd(prefix+"calc 'sum(t)' && "+prefix+'end')]
        data=dict(cmds=calls,turns=1,breaks=[0],failure={},nonzero=0,miss=0,toolsSeen=[])
        ops=[['see'],['sense','1'],['sense','2'],['calc','sum(t)'],['end']]
        self.assertFalse(desktop.reconcile('s',data,ops,{'s'})[1])
        bad=ops[:1]+ops[1:3][::-1]+ops[3:]
        self.assertTrue(desktop.reconcile('s',data,bad,{'s'})[1])
        data['cmds']=calls[:1]+[cmd(prefix+'sense 2'),cmd(prefix+'sense 1')]+calls[2:]
        stats,issues=desktop.reconcile('s',data,ops,{'s'})
        self.assertEqual(stats['reordered_read'],1)
        self.assertEqual(issues,[])
        data['cmds']+=[cmd('python3 -B GATEDIR/elsewhere see')]
        self.assertTrue(desktop.reconcile('s',data,ops,{'s','elsewhere'})[1])
        data['cmds'][-1]=cmd('echo outside_file')
        self.assertTrue(desktop.reconcile('s',data,ops,{'s'})[1])
        data['cmds'][-1]=cmd('G="GATE"; P="python3 -B \'$G\'"; $P calc 5')
        updated=dict(data,failure={str(len(data['cmds'])-1):[127,'no such file or directory']},nonzero=1)
        self.assertFalse(desktop.reconcile('s',updated,ops,{'s'})[1])
        outside=cmd("python3 -B '/tmp/nothing/other' sense 1")
        data['cmds'][-1]=outside
        self.assertTrue(desktop.reconcile('s',data,ops,{'s'})[1])

    def test_parallel_limit(self):
        def line(expr):
            return '/bin/zsh -lc '+shlex.quote('python3 -B GATE '+expr)
        ops=[['see']]+[['read']]*23+[['end']]
        commands=[line('see')]+[line('read')]*20+[line('calc 2')]+[line('read')]*3+[line('end')]
        receipt=dict(cmds=commands,turns=1,breaks=[0],failure={},nonzero=0,miss=0,toolsSeen=[],limited={'21':1})
        counters,issues=desktop.reconcile('x',receipt,ops,{'x'})
        self.assertEqual(issues,[])
        self.assertEqual(counters['limited_in_parallel'],1)
        self.assertTrue(desktop.reconcile('x',dict(receipt,limited={}),ops,{'x'})[1])

    def test_redundant_fill(self):
        row=dict(good=[1]*16,taken=[0]*16,tapped=[0]*16)
        self.assertEqual(redundancy.effects([row],{1},1),0)
        self.assertEqual(redundancy.effects([row],{1},4),1)
        row['tapped'][3]=1
        self.assertEqual(redundancy.effects([row],{1},4),0)
        self.assertEqual(redundancy.targets({1},[1,4],1)['only_wrong_can_add'],1)
        self.assertEqual(redundancy.targets({4},[1,4],1)['only_correct_can_add'],1)
        self.assertEqual(redundancy.targets({1,4},[1,4],1)['neither_can_add'],1)
        self.assertEqual(redundancy.targets(set(),[1,4],1)['both_can_add'],1)
        with self.assertRaises(ValueError):
            redundancy.targets({1},[4],1)

    def test_position_balance_and_hidden_alternative(self):
        sample=dict(good=[1]+[0]*15,tapped=[0]*16,taken=[0]*16,t=list(range(1,17)),fee=[0]*16)
        rotated=redundancy.rotation([sample])
        self.assertEqual([redundancy.effects(rotated,set(),j) for j in range(1,17)],[1]*16)
        known=frozenset([6,7,8,13,14,15,16])
        code='sum(good and not taken and not tapped and ((t==1) or (6<=t<=8) or t>=13))'
        action={'action':'calc','expr':code,'response':'[1]'}
        visit=dict(kind='L',view={'request':''},initial={},final={},outcome=None,
                   details=[{'read':[(19,-1,'P',0,'m1')]}]*18+[action])
        bank={'m1':(known,known|{3})}
        changes=redundancy.last_selection(visit,bank,dict(quiet=[sample]))
        self.assertEqual(changes['quiet'],dict(written_source=1,written_missing=1,source_missing=0))
        action['response']='[0]'
        with self.assertRaises(ValueError):
            redundancy.last_selection(visit,bank,dict(quiet=[sample]))

    def test_incident_evidence(self):
        with TemporaryDirectory() as tmp,closing(sqlite3.connect(':memory:')) as db:
            root=Path(tmp)
            where=root/'work/technical/host-list.json'
            where.parent.mkdir(parents=True)
            db.executescript('''
              create table calls(token,model,tick,room,arm,initial,desk);
              create table ops(token,seq,cmd,detail);
              insert into calls values('u1','m1',0,1,'P','{}','{}'),('u0','m2',0,0,'P','{}','{}');
            ''')
            for j,cmd in enumerate(['see','sense','end']):
                db.execute('insert into ops values(?,?,?,?)',('u0',j,json.dumps([cmd]),json.dumps({'action':cmd})))
            def shell(s):
                return '/bin/zsh -lc '+shlex.quote(s)
            command=shell('python3 -B '+str(root/'source/conduct.py')+' 12')
            trace={'u0':{'cmds':[shell('python3 -B GATE see'),command,shell('python3 -B GATE sense'),
                                   shell('python3 -B GATE end')],'failure':{}}}
            meta={'u0':{'id':'thread'}}
            data=dict(seat='u0',thread='thread',sequence=1,exitCode=0,status='completed',
                      command=command.replace(str(root),'PRIVATE'),matchedParentEvents=0,
                      response=['sealed 0/580, wave 1/13, waiting 2','m1 u1','m2 u0'])
            where.write_text(json.dumps(data))
            found,events=incidents.inspect(root,db,meta,trace)
            self.assertEqual(found[0]['room'],1)
            self.assertEqual(found[0]['listed_rooms'],[1,2])
            self.assertEqual(events,{'u0':{1}})
            data['response'].pop()
            where.write_text(json.dumps(data))
            with self.assertRaises(ValueError):
                incidents.inspect(root,db,meta,trace)
            where.unlink()
            where=where.with_name('host-invalid.json')
            source=root/'source/conduct.py'
            source.parent.mkdir()
            source.write_bytes(Path(__file__).with_name('conduct.py').read_bytes())
            cmd=shell('python3 -B '+str(source)+' read')
            trace['u0'].update(failure={'1':[1,'other']},nonzero=1,miss=0,toolsSeen=[],turns=1,breaks=[0])
            trace['u0']['cmds'][1]=cmd
            data.update(command=cmd.replace(str(root),'PRIVATE'),exitCode=1,status='failed',
                        response=['Traceback (most recent call last):',
                                  '  File "PRIVATE/source/conduct.py", line 11, in <module>',
                                  source.read_text().splitlines()[10],'                         ~~~^^^^^^^^^^^^^',
                                  "ValueError: invalid literal for int() with base 10: 'read'"])
            where.write_text(json.dumps(data))
            found,events=incidents.inspect(root,db,meta,trace)
            self.assertEqual(found[0]['listed'],0)
            self.assertTrue(found[0]['rejected'])
            stats,issues=desktop.reconcile('u0',trace['u0'],[['see'],['sense'],['end']],meta,events['u0'])
            self.assertEqual((stats['host_rejected'],stats['host_list'],issues),(1,0,[]))
            data['response'].append('unexplained output')
            where.write_text(json.dumps(data))
            with self.assertRaises(ValueError):
                incidents.inspect(root,db,meta,trace)


if __name__=='__main__':
    unittest.main()
